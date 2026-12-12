import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from google import genai
from google.genai import types

# Approximate pricing for Gemini 2.5 Flash on Vertex AI (USD per 1M tokens)
PRICE_INPUT_PER_M = 0.30
PRICE_OUTPUT_PER_M = 2.50
USD_TO_JPY = 150.0

REPO_DIR = Path("/tmp/repo")


def env_required(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return val


def github_request(method: str, path: str, token: str, payload: dict | None = None) -> dict | list:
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
            "User-Agent": "gcp-personal-devin-planner",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def clone_repo(repo: str, token: str) -> None:
    if REPO_DIR.exists():
        subprocess.run(["rm", "-rf", str(REPO_DIR)], check=True)
    clone_url = f"https://x-access-token:{token}@github.com/{repo}.git"
    # Avoid printing token in logs
    result = subprocess.run(
        ["git", "clone", "--depth", "1", clone_url, str(REPO_DIR)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git clone failed for {repo} (exit={result.returncode})")
    print(f"[info] Cloned {repo} into {REPO_DIR}")


def safe_resolve(rel_path: str) -> Path:
    target = (REPO_DIR / rel_path).resolve()
    root = REPO_DIR.resolve()
    if target != root and root not in target.parents:
        raise ValueError("Path escapes repository root")
    return target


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


TOOL_MAP = {
    "list_files": list_files,
    "search_text": search_text,
    "read_file": read_file,
}


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens / 1_000_000) * PRICE_INPUT_PER_M + (
        output_tokens / 1_000_000
    ) * PRICE_OUTPUT_PER_M


def run_planner(
    project_id: str,
    location: str,
    model: str,
    repo: str,
    issue: dict,
    comments: list[dict],
    max_turns: int,
    max_budget_usd: float,
) -> tuple[str, dict]:
    client = genai.Client(vertexai=True, project=project_id, location=location)

    system_instruction = (
        "あなたは対象リポジトリのコードベースを読み取り専用で調査し、実装前の実行計画を策定するソフトウェアエンジニアです。\n"
        "ルール:\n"
        "1. 必ずツール (list_files, search_text, read_file) を使ってリポジトリの実際の構成・既存実装・規約 (AGENTS.md 等) を確認すること。\n"
        "2. 推測でファイルパスやコード内容を書かず、実際に読んだ事実に基づいて計画を作成すること。\n"
        "3. 外部URL (X/Twitter 等) の中身を直接取得できない場合は、その旨と人間・後続処理で確認が必要な情報 (日時・会場・画像・文言等) を明確に列挙すること。\n"
        "4. 絵文字は一切使用しないこと。\n"
        "5. 最終回答は日本語の Markdown で、以下の4セクションを必ず含めること:\n"
        "   - ## 1. 背景・要望の整理\n"
        "   - ## 2. 調査結果と影響範囲\n"
        "   - ## 3. 実行計画（ステップと検証方法）\n"
        "   - ## 4. 前提・確認事項\n"
    )

    comment_text = "\n\n".join(
        f"- @{c.get('user', {}).get('login', 'unknown')}: {c.get('body', '')}"
        for c in comments[:10]
    )
    user_prompt = (
        f"対象リポジトリ: {repo}\n"
        f"Issue #{issue['number']}: {issue.get('title', '')}\n\n"
        f"### Issue 本文\n{issue.get('body') or '(本文なし)'}\n\n"
        f"### 既存コメント\n{comment_text or '(なし)'}\n\n"
        "まずはリポジトリの構造や既存の類似実装・規約を調査し、具体的な実行計画を策定してください。"
    )

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=[list_files, search_text, read_file],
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
        print(
            f"[turn {turn}] in={total_in} out={total_out} est_cost=${cost_usd:.4f}"
        )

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
                            text="調査上限に達しました。これまでに取得した事実のみをもとに、最終的な実行計画を出力してください。"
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
            print(f"  [tool] {fn_name}({fn_args})")
            fn = TOOL_MAP.get(fn_name)
            if fn is None:
                tool_out = f"Error: unknown tool {fn_name}"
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
    metrics = {
        "model": model,
        "turns": turns,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "cost_usd": cost_usd,
        "cost_jpy": cost_usd * USD_TO_JPY,
        "stop_reason": stop_reason,
        "execution_id": os.environ.get("CLOUD_RUN_EXECUTION", "local"),
    }
    return final_text.strip(), metrics


def main() -> int:
    repo = env_required("TARGET_REPO")
    issue_number = int(env_required("ISSUE_NUMBER"))
    github_token = env_required("GITHUB_TOKEN")
    project_id = env_required("GCP_PROJECT_ID")
    location = os.environ.get("GCP_LOCATION", "us-central1").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
    max_turns = int(os.environ.get("MAX_TURNS", "15"))
    max_budget_usd = float(os.environ.get("MAX_BUDGET_USD", "0.30"))

    print(f"[start] repo={repo} issue=#{issue_number} model={model} location={location}")
    issue = github_request("GET", f"/repos/{repo}/issues/{issue_number}", github_token)
    comments = github_request(
        "GET", f"/repos/{repo}/issues/{issue_number}/comments", github_token
    )
    assert isinstance(issue, dict) and isinstance(comments, list)

    clone_repo(repo, github_token)

    plan_md, metrics = run_planner(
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
        "### 実行メタデータ (Personal Devin Planner)\n"
        f"- Model: `{metrics['model']}` (`{location}`)\n"
        f"- Turns: `{metrics['turns']}` / `{max_turns}` (status: `{metrics['stop_reason']}`)\n"
        f"- Tokens: input `{metrics['input_tokens']:,}` / output `{metrics['output_tokens']:,}`\n"
        f"- Estimated Cost: `${metrics['cost_usd']:.4f}` (約 `{metrics['cost_jpy']:.2f} JPY`)\n"
        f"- Execution ID: `{metrics['execution_id']}`\n"
    )
    body = f"{plan_md}{footer}"

    posted = github_request(
        "POST",
        f"/repos/{repo}/issues/{issue_number}/comments",
        github_token,
        payload={"body": body},
    )
    print(f"[done] Posted comment: {posted.get('html_url') if isinstance(posted, dict) else 'ok'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"[fatal] {e}", file=sys.stderr)
        sys.exit(1)
