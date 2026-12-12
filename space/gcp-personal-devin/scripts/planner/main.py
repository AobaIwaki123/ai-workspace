import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from google import genai
from google.genai import types

# Approximate pricing for Gemini Flash tier on Vertex AI (USD per 1M tokens)
PRICE_INPUT_PER_M = 0.30
PRICE_OUTPUT_PER_M = 2.50
USD_TO_JPY = 150.0

REPO_DIR = Path("/tmp/repo")


def env_required(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return val


def github_request(
    method: str, path: str, token: str, payload: dict | None = None
) -> dict | list:
    url = f"https://api.github.com{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "gcp-personal-devin-agent",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def clone_repo(repo: str, token: str) -> str:
    if REPO_DIR.exists():
        subprocess.run(["rm", "-rf", str(REPO_DIR)], check=True)
    clone_url = f"https://x-access-token:{token}@github.com/{repo}.git"
    result = subprocess.run(
        ["git", "clone", "--depth", "1", clone_url, str(REPO_DIR)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git clone failed for {repo} (exit={result.returncode})")
    branch = subprocess.check_output(
        ["git", "-C", str(REPO_DIR), "rev-parse", "--abbrev-ref", "HEAD"], text=True
    ).strip()
    print(f"[info] Cloned {repo} (base={branch}) into {REPO_DIR}")
    return branch


def safe_resolve(rel_path: str) -> Path:
    target = (REPO_DIR / rel_path).resolve()
    root = REPO_DIR.resolve()
    if target != root and root not in target.parents:
        raise ValueError("Path escapes repository root")
    return target


# --- Read-only tools (shared by plan & implement) ---


def list_files(path: str = ".", max_depth: int = 3) -> str:
    """List files and directories under the repository path up to max_depth."""
    try:
        target = safe_resolve(path)
    except ValueError as e:
        return f"Error: {e}"
    if not target.exists():
        return f"Error: path does not exist: {path}"
    ignore_dirs = {".git", "node_modules", "dist", ".worktrees", "bin"}
    lines: list[str] = []
    root_depth = len(target.parts)
    for current, dirs, files in os.walk(target):
        cur_path = Path(current)
        depth = len(cur_path.parts) - root_depth
        dirs[:] = sorted(d for d in dirs if d not in ignore_dirs)
        if depth >= max_depth:
            dirs[:] = []
        rel_dir = cur_path.relative_to(REPO_DIR)
        prefix = "" if str(rel_dir) == "." else f"{rel_dir}/"
        for d in dirs:
            lines.append(f"{prefix}{d}/")
        for f in sorted(files):
            lines.append(f"{prefix}{f}")
        if len(lines) >= 200:
            lines.append("... (truncated at 200 entries)")
            break
    return "\n".join(lines) if lines else "(empty)"


def search_text(query: str, path: str = ".") -> str:
    """Search for text in the repository using ripgrep (fixed-string case-insensitive)."""
    try:
        target = safe_resolve(path)
    except ValueError as e:
        return f"Error: {e}"
    if not target.exists():
        return f"Error: path does not exist: {path}"
    res = subprocess.run(
        [
            "rg",
            "--fixed-strings",
            "--ignore-case",
            "--line-number",
            "--max-count",
            "5",
            "--glob",
            "!.git",
            "--glob",
            "!node_modules",
            "--glob",
            "!dist",
            query,
            str(target),
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode == 1:
        return "No matches found."
    if res.returncode != 0:
        return f"Search error: {res.stderr[:500]}"
    out_lines = res.stdout.splitlines()
    normalized = [line.replace(f"{REPO_DIR}/", "") for line in out_lines[:60]]
    if len(out_lines) > 60:
        normalized.append(f"... (truncated, total {len(out_lines)} lines)")
    return "\n".join(normalized)


def read_file(path: str, start_line: int = 1, end_line: int = 200) -> str:
    """Read lines [start_line..end_line] (1-indexed, inclusive) of a file in the repository."""
    try:
        target = safe_resolve(path)
    except ValueError as e:
        return f"Error: {e}"
    if not target.is_file():
        return f"Error: file not found: {path}"
    start = max(1, int(start_line))
    end = min(start + 249, max(start, int(end_line)))
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return f"Error reading file: {e}"
    all_lines = text.splitlines()
    snippet = all_lines[start - 1 : end]
    numbered = [f"{i}: {line}" for i, line in enumerate(snippet, start=start)]
    joined = "\n".join(numbered)
    if len(joined) > 12000:
        joined = joined[:12000] + "\n... (truncated at 12000 chars)"
    return f"File: {path} (total lines: {len(all_lines)})\n{joined}"


def fetch_x_post(url: str) -> str:
    """Fetch public X (Twitter) post text, expanded URLs, and image URLs via api.fxtwitter.com."""
    m = re.search(
        r"https?://(?:www\.)?(?:x\.com|twitter\.com)/([A-Za-z0-9_]+)/status/(\d+)",
        url.strip(),
    )
    if not m:
        return "Error: URL must be an X/Twitter status URL (https://x.com/<user>/status/<id>)"
    user, status_id = m.group(1), m.group(2)
    api_url = f"https://api.fxtwitter.com/{user}/status/{status_id}"
    req = urllib.request.Request(
        api_url,
        headers={"User-Agent": "gcp-personal-devin-agent/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return f"Error fetching X post: {exc}"
    tweet = data.get("tweet") or {}
    photos = (tweet.get("media") or {}).get("photos") or []
    facets = (tweet.get("raw_text") or {}).get("facets") or []
    expanded_urls = [
        f.get("replacement")
        for f in facets
        if f.get("type") == "url" and f.get("replacement")
    ]
    result = {
        "url": tweet.get("url") or f"https://x.com/{user}/status/{status_id}",
        "author": {
            "name": (tweet.get("author") or {}).get("name"),
            "screen_name": (tweet.get("author") or {}).get("screen_name"),
        },
        "created_at": tweet.get("created_at"),
        "text": tweet.get("text"),
        "expanded_urls": expanded_urls,
        "image_urls": [p.get("url") for p in photos if p.get("url")],
    }
    return json.dumps(result, ensure_ascii=False, indent=2)


# --- Write & command tools (implement mode only) ---


def write_file(path: str, content: str) -> str:
    """Create or overwrite a file in the repository with the given UTF-8 content."""
    try:
        target = safe_resolve(path)
    except ValueError as e:
        return f"Error: {e}"
    if ".git" in target.relative_to(REPO_DIR).parts:
        return "Error: writing inside .git is forbidden"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"OK: wrote {len(content)} chars to {path}"


def edit_file(path: str, target_text: str, replacement_text: str) -> str:
    """Replace an exact occurrence of target_text with replacement_text in a file."""
    try:
        target = safe_resolve(path)
    except ValueError as e:
        return f"Error: {e}"
    if not target.is_file():
        return f"Error: file not found: {path}"
    if ".git" in target.relative_to(REPO_DIR).parts:
        return "Error: editing inside .git is forbidden"
    original = target.read_text(encoding="utf-8")
    count = original.count(target_text)
    if count == 0:
        return f"Error: target_text not found in {path}"
    if count > 1:
        return f"Error: target_text matched {count} times in {path}; provide more surrounding context"
    updated = original.replace(target_text, replacement_text, 1)
    target.write_text(updated, encoding="utf-8")
    return f"OK: updated {path}"


def run_command(command: str) -> str:
    """Run a verification or build shell command inside the repository root (no git push/commit)."""
    blocked = ("git push", "git commit", "git checkout main", "rm -rf /", "curl ", "wget ")
    lower = command.lower()
    for b in blocked:
        if b in lower:
            return f"Error: command containing '{b}' is not allowed in run_command"
    try:
        res = subprocess.run(
            ["bash", "-c", command],
            cwd=str(REPO_DIR),
            capture_output=True,
            text=True,
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        return "Error: command timed out after 180s"
    combined = (res.stdout or "") + ("\n[stderr]\n" + res.stderr if res.stderr else "")
    if len(combined) > 8000:
        combined = combined[:4000] + "\n... (truncated) ...\n" + combined[-4000:]
    return f"exit_code={res.returncode}\n{combined}"


READ_TOOLS = [list_files, search_text, read_file, fetch_x_post]
IMPLEMENT_TOOLS = [
    list_files,
    search_text,
    read_file,
    fetch_x_post,
    write_file,
    edit_file,
    run_command,
]

TOOL_MAP = {
    "list_files": list_files,
    "search_text": search_text,
    "read_file": read_file,
    "fetch_x_post": fetch_x_post,
    "write_file": write_file,
    "edit_file": edit_file,
    "run_command": run_command,
}


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens / 1_000_000) * PRICE_INPUT_PER_M + (
        output_tokens / 1_000_000
    ) * PRICE_OUTPUT_PER_M


def build_system_instruction(mode: str) -> str:
    if mode == "implement":
        return (
            "あなたは対象リポジトリの Issue と計画コメントをもとに、コード変更・検証を行うソフトウェアエンジニアです。\n"
            "ルール:\n"
            "1. まず Issue 本文と既存コメント（実行計画および補足情報）をすべて確認すること。\n"
            "2. Issue やコメントに X (Twitter) の URL が含まれる場合は、必ず fetch_x_post ツールで投稿本文・展開済み URL・添付画像 URL を自力で取得すること。\n"
            "3. ツールで取得できない確定情報がどうしても不足している場合のみ、推測でダミー値を入れずファイル変更を行わずに不足情報を明記して終了すること。\n"
            "4. 変更を行った場合は、必ずリポジトリの規約（AGENTS.md 等）に従い、run_command で検証（例: make sync, npm --prefix apps/web ci, make verify 等）を実行して成功を確認すること。\n"
            "5. git commit / git push / PR 作成は外側のプログラムが自動実行するため、run_command では実行しないこと。\n"
            "6. 絵文字は一切使用しないこと（取得した X 投稿の絵文字もコード・JSON の表示テキストに入れる際は規約に合わせて除去すること）。\n"
            "7. 最終回答は日本語の Markdown で「変更内容」「検証結果」「注意点（ある場合）」を簡潔に記載すること。\n"
        )
    return (
        "あなたは対象リポジトリのコードベースを読み取り専用で調査し、後続の実装ジョブへの引き継ぎ仕様書となる実行計画を策定するソフトウェアエンジニアです。\n"
        "ルール:\n"
        "1. 必ずツール (list_files, search_text, read_file, fetch_x_post) を使ってリポジトリの実際の構成・既存実装・規約 (AGENTS.md 等) および X 投稿の内容を確認すること。\n"
        "2. 推測でファイルパスやコード内容を書かず、実際に読んだ事実に基づいて具体的なファイルパス・対象データ構造・検証コマンドを明記すること。\n"
        "3. Issue に X (Twitter) の URL が含まれる場合は、必ず fetch_x_post で本文・展開済み URL・添付画像 URL を自力取得して計画に反映すること。\n"
        "4. 絵文字は一切使用しないこと。\n"
        "5. 最終回答は日本語の Markdown で、以下の4セクションを必ず含めること:\n"
        "   - ## 1. 背景・要望の整理\n"
        "   - ## 2. 調査結果と影響範囲\n"
        "   - ## 3. 実行計画（ステップと検証方法）\n"
        "   - ## 4. 前提・確認事項\n"
    )


def run_agent(
    mode: str,
    project_id: str,
    location: str,
    model: str,
    repo: str,
    issue: dict,
    comments: list[dict],
    max_turns: int,
    max_budget_usd: float,
) -> tuple[str, dict]:
    started_at = time.monotonic()
    client = genai.Client(vertexai=True, project=project_id, location=location)
    system_instruction = build_system_instruction(mode)
    tools = IMPLEMENT_TOOLS if mode == "implement" else READ_TOOLS

    comment_text = "\n\n".join(
        f"- @{c.get('user', {}).get('login', 'unknown')} ({c.get('created_at', '')}):\n{c.get('body', '')}"
        for c in comments[:20]
    )
    action_hint = (
        "Issue 本文と既存コメント（実行計画・補足情報）に基づき、必要なファイルを編集して検証コマンドを実行してください。"
        if mode == "implement"
        else "リポジトリの構造や既存の類似実装・規約を調査し、後続の実装ジョブが迷わず着手できる実行計画を策定してください。"
    )
    user_prompt = (
        f"対象リポジトリ: {repo}\n"
        f"モード: {mode}\n"
        f"Issue #{issue['number']}: {issue.get('title', '')}\n\n"
        f"### Issue 本文\n{issue.get('body') or '(本文なし)'}\n\n"
        f"### 既存コメント\n{comment_text or '(なし)'}\n\n"
        f"{action_hint}"
    )

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=tools,
        temperature=0.2,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    contents: list[types.Content] = [
        types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)])
    ]

    total_in = 0
    total_out = 0
    turns = 0
    final_text = ""
    stop_reason = "completed"
    tool_counter: Counter[str] = Counter()

    for turn in range(1, max_turns + 1):
        turns = turn
        resp = client.models.generate_content(
            model=model,
            contents=contents,
            config=config,
        )
        if resp.usage_metadata:
            total_in += resp.usage_metadata.prompt_token_count or 0
            total_out += resp.usage_metadata.candidates_token_count or 0

        cost_usd = estimate_cost_usd(total_in, total_out)
        print(f"[turn {turn}] in={total_in} out={total_out} est_cost=${cost_usd:.4f}")

        candidate = resp.candidates[0] if resp.candidates else None
        if not candidate or not candidate.content:
            stop_reason = "empty_response"
            break

        contents.append(candidate.content)

        function_calls = [
            p.function_call
            for p in (candidate.content.parts or [])
            if p.function_call is not None
        ]

        if not function_calls:
            final_text = resp.text or ""
            break

        if cost_usd >= max_budget_usd or turn == max_turns:
            stop_reason = (
                "budget_limit_reached"
                if cost_usd >= max_budget_usd
                else "max_turns_reached"
            )
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text="実行上限に達しました。ここまでの結果のみをもとに最終報告を出力してください。"
                        )
                    ],
                )
            )
            final_resp = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                ),
            )
            if final_resp.usage_metadata:
                total_in += final_resp.usage_metadata.prompt_token_count or 0
                total_out += final_resp.usage_metadata.candidates_token_count or 0
            final_text = final_resp.text or ""
            break

        response_parts: list[types.Part] = []
        for fc in function_calls:
            fn_name = fc.name
            fn_args = dict(fc.args) if fc.args else {}
            tool_counter[fn_name] += 1
            print(f"  [tool] {fn_name}({list(fn_args.keys())})")
            fn = TOOL_MAP.get(fn_name)
            if fn is None or fn not in tools:
                tool_out = f"Error: tool {fn_name} is not enabled in mode={mode}"
            else:
                try:
                    tool_out = fn(**fn_args)
                except Exception as exc:
                    tool_out = f"Error executing {fn_name}: {exc}"
            response_parts.append(
                types.Part.from_function_response(
                    name=fn_name,
                    response={"result": tool_out},
                )
            )
        contents.append(types.Content(role="user", parts=response_parts))

    cost_usd = estimate_cost_usd(total_in, total_out)
    duration_sec = round(time.monotonic() - started_at, 2)
    metrics = {
        "event": "agent_run",
        "mode": mode,
        "repo": repo,
        "issue_number": issue["number"],
        "model": model,
        "location": location,
        "turns": turns,
        "max_turns": max_turns,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "cost_usd": round(cost_usd, 6),
        "cost_jpy": round(cost_usd * USD_TO_JPY, 2),
        "duration_sec": duration_sec,
        "stop_reason": stop_reason,
        "tool_calls": dict(tool_counter),
        "execution_id": os.environ.get("CLOUD_RUN_EXECUTION", "local"),
    }
    return final_text.strip(), metrics


def create_branch_commit_and_pr(
    repo: str,
    base_branch: str,
    issue: dict,
    summary_md: str,
    footer_md: str,
    github_token: str,
) -> str | None:
    status = subprocess.check_output(
        ["git", "-C", str(REPO_DIR), "status", "--porcelain"], text=True
    ).strip()
    if not status:
        print("[info] No file changes detected; skipping PR creation.")
        return None

    issue_num = issue["number"]
    branch = f"feat/agent-issue-{issue_num}"
    subprocess.run(
        ["git", "-C", str(REPO_DIR), "checkout", "-B", branch], check=True
    )
    subprocess.run(
        ["git", "-C", str(REPO_DIR), "config", "user.name", "personal-devin-agent"],
        check=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(REPO_DIR),
            "config",
            "user.email",
            "personal-devin-agent@users.noreply.github.com",
        ],
        check=True,
    )
    subprocess.run(["git", "-C", str(REPO_DIR), "add", "-A"], check=True)
    commit_msg = f"feat: resolve issue #{issue_num}"
    subprocess.run(
        ["git", "-C", str(REPO_DIR), "commit", "-m", commit_msg], check=True
    )
    push_res = subprocess.run(
        ["git", "-C", str(REPO_DIR), "push", "--force", "-u", "origin", branch],
        capture_output=True,
        text=True,
    )
    if push_res.returncode != 0:
        raise RuntimeError(
            f"git push failed (exit={push_res.returncode}): {push_res.stderr[:500]}"
        )

    pr_title = f"feat: #{issue_num} {issue.get('title', '').strip()}"
    pr_body = f"Closes #{issue_num}\n\n{summary_md}{footer_md}"

    # Reuse existing open PR if present
    existing = github_request(
        "GET",
        f"/repos/{repo}/pulls?state=open&head={repo.split('/')[0]}:{branch}",
        github_token,
    )
    if isinstance(existing, list) and existing:
        pr_num = existing[0]["number"]
        pr = github_request(
            "PATCH",
            f"/repos/{repo}/pulls/{pr_num}",
            github_token,
            payload={"title": pr_title, "body": pr_body},
        )
    else:
        pr = github_request(
            "POST",
            f"/repos/{repo}/pulls",
            github_token,
            payload={
                "title": pr_title,
                "head": branch,
                "base": base_branch,
                "body": pr_body,
            },
        )
    assert isinstance(pr, dict)
    return pr.get("html_url")


def main() -> int:
    mode = os.environ.get("MODE", "plan").strip().lower()
    if mode not in ("plan", "implement"):
        raise RuntimeError(f"Unsupported MODE: {mode}")

    repo = env_required("TARGET_REPO")
    issue_number = int(env_required("ISSUE_NUMBER"))
    github_token = env_required("GITHUB_TOKEN")
    project_id = env_required("GCP_PROJECT_ID")
    location = os.environ.get("GCP_LOCATION", "global").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash").strip()
    default_turns = "20" if mode == "implement" else "15"
    default_budget = "0.50" if mode == "implement" else "0.30"
    max_turns = int(os.environ.get("MAX_TURNS", default_turns))
    max_budget_usd = float(os.environ.get("MAX_BUDGET_USD", default_budget))

    print(
        f"[start] mode={mode} repo={repo} issue=#{issue_number} model={model} location={location}"
    )
    issue = github_request("GET", f"/repos/{repo}/issues/{issue_number}", github_token)
    comments = github_request(
        "GET", f"/repos/{repo}/issues/{issue_number}/comments", github_token
    )
    assert isinstance(issue, dict) and isinstance(comments, list)

    base_branch = clone_repo(repo, github_token)

    result_md, metrics = run_agent(
        mode=mode,
        project_id=project_id,
        location=location,
        model=model,
        repo=repo,
        issue=issue,
        comments=comments,
        max_turns=max_turns,
        max_budget_usd=max_budget_usd,
    )

    footer = (
        "\n\n---\n"
        f"### 実行メタデータ (Personal Devin / mode={mode})\n"
        f"- Model: `{metrics['model']}` (`{location}`)\n"
        f"- Turns: `{metrics['turns']}` / `{max_turns}` (status: `{metrics['stop_reason']}`)\n"
        f"- Tokens: input `{metrics['input_tokens']:,}` / output `{metrics['output_tokens']:,}`\n"
        f"- Estimated Cost: `${metrics['cost_usd']:.4f}` (約 `{metrics['cost_jpy']:.2f} JPY`)\n"
        f"- Duration: `{metrics['duration_sec']}s`\n"
        f"- Execution ID: `{metrics['execution_id']}`\n"
    )

    pr_url = None
    if mode == "implement":
        pr_url = create_branch_commit_and_pr(
            repo=repo,
            base_branch=base_branch,
            issue=issue,
            summary_md=result_md,
            footer_md=footer,
            github_token=github_token,
        )
        metrics["pr_url"] = pr_url
        if pr_url:
            comment_body = f"実装 PR を作成しました: {pr_url}\n\n{result_md}{footer}"
        else:
            comment_body = f"コード変更は行いませんでした。\n\n{result_md}{footer}"
    else:
        comment_body = f"{result_md}{footer}"

    posted = github_request(
        "POST",
        f"/repos/{repo}/issues/{issue_number}/comments",
        github_token,
        payload={"body": comment_body},
    )
    # Emit single-line structured JSON for Cloud Logging retrospective analysis
    print(json.dumps(metrics, ensure_ascii=False))
    print(
        f"[done] Posted comment: {posted.get('html_url') if isinstance(posted, dict) else 'ok'}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"[fatal] {e}", file=sys.stderr)
        sys.exit(1)
