# 【Tech Blog 草案 3】Go 1.24 の弱参照（`weak.Pointer`）を使い倒す：GC と協調する自動回収キャッシュの境界線

- **ターゲットカンファレンス**: Go Conference (登壇カテゴリ: メモリ管理・GC・新言語仕様)
- **発表時間目安**: 20〜30 分

---

## 1. はじめに（課題意識とフック）

長年「Go には弱参照（Weak Reference）が存在しない」と言われ続けてきました。Java や Python、C# では当たり前のようにインメモリキャッシュや循環参照の回避に使われている弱参照ですが、Go では `runtime.SetFinalizer` という極めて扱いにくい仕組みで代用するしかありませんでした。

しかし Go 1.24 において、標準ライブラリに待望の **`weak` パッケージ (`weak.Make`, `weak.Pointer`)** が正式導入されました。

> 「Go の弱参照は、GC（ガベージコレクタ）のどのフェーズで回収されるのか？」  
> 「TTL 管理や LRU リストを自前で作らなくても、本当に『メモリが足りなくなったら勝手に消えるキャッシュ』が作れるのか？」

本記事では、`weak.Pointer` の内部構造（Weak Handle テーブル）を読み解き、実際に意図的なメモリプレッシャーをかけて「弱参照が nil に化ける瞬間」を実験的に観測します。

---

## 2. なぜこれまで導入されず、Go 1.24 で入ったのか？

### 従来の `runtime.SetFinalizer` が抱えていた地獄
1. **オブジェクトの寿命の延長**: ファイナライザが登録されたオブジェクトは、GC の 1 回目では解放されず、専用の goroutine でファイナライザが実行された後の「2 回目の GC」でようやく回収される。
2. **循環参照で永久リーク**: オブジェクト同士が相互参照しているとファイナライザが絶対に呼ばれず、メモリリークする。
3. **STW への影響**: GC のレイテンシを悪化させる原因になっていた。

### Go 1.24 `weak.Pointer` の設計思想
Go 1.24 の弱参照は、GC のマークフェーズ（Marking Phase）と密接に統合されています。
- **強参照（Strong Reference）の走査**: ルートから到達可能なオブジェクトをマーク。
- **弱参照の無効化**: マークされなかったオブジェクトへの `weak.Pointer` は、GC サイクルのスイープフェーズ開始前に**ランタイムによってアトミックに nil にクリア**される。
- ファイナライザのようにオブジェクトをゾンビ化（復活）させず、GC の 1 サイクルで完全にメモリが回収されます。

---

## 3. 実験：弱参照キャッシュはインメモリキャッシュを救うか？

### 検証コードの設計
```go
package main

import (
    "fmt"
    "runtime"
    "weak"
)

type HeavyData struct {
    Payload [1024 * 1024]byte // 1MB
}

func main() {
    data := new(HeavyData)
    w := weak.Make(data)

    fmt.Println("作成直後:", w.Value() != nil) // true

    // 強参照を捨てる
    data = nil

    // GC を強制トリガー
    runtime.GC()

    fmt.Println("GC 実行後:", w.Value() != nil) // false (自動解放！)
}
```

### 追試ポイント
1. **部分的な参照保持**: スライスの要素の一部だけが外部で参照されている場合、弱参照全体はどう振る舞うか？
2. **メモリリミット（`GOMEMLIMIT`）との連動**: メモリが上限に近づいたとき、弱参照キャッシュがどう段階的に刈り取られるかを観測。
3. **キャッシュヒット率と GC 頻度のトレードオフ**: 頻繁に GC が走る環境で弱参照を使うと、キャッシュヒット率が急激に低下する「逆効果パターン」の検証。

---

## 4. Go Conference トークとしての見どころ

- **Go GC の内部ステップ（Concurrent Mark & Sweep）の解説**:
  - 弱参照が「いつ、誰によって nil に書き換えられているか」をランタイムコード（`runtime/mheap.go` 等）をベースに図解。
- **実践的な設計パターン**:
  - `sync.Map` と `weak.Pointer` を組み合わせた「リークフリーなインメモリキャッシュ」の正しい実装パターンの提示。

---

## 5. 参考文献

- [Go 1.24 Release Notes - weak package](https://go.dev/doc/go1.24#weak)
- [Proposal: add weak pointers to standard library (GitHub Issue #67552)](https://github.com/golang/go/issues/67552)
- [Go Garbage Collector Guide (Official Documentation)](https://go.dev/doc/gc-guide)
