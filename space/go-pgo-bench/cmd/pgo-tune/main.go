package main

import (
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"sort"
	"strings"
	"time"

	"github.com/google/pprof/profile"
)

type stringSlice []string

func (s *stringSlice) String() string {
	return strings.Join(*s, ", ")
}

func (s *stringSlice) Set(val string) error {
	*s = append(*s, val)
	return nil
}

func main() {
	var (
		urls       stringSlice
		outputPath string
		timeout    time.Duration
		showTop    int
	)

	flag.Var(&urls, "url", "pprof profile URL (e.g. http://localhost:8080/debug/pprof/profile?seconds=5). Can be specified multiple times.")
	flag.StringVar(&outputPath, "out", "default.pgo", "Output path for the combined PGO profile")
	flag.DurationVar(&timeout, "timeout", 60*time.Second, "HTTP timeout for profile collection")
	flag.IntVar(&showTop, "top", 5, "Number of top hot functions to display")
	flag.Parse()

	if len(urls) == 0 {
		fmt.Println("使用方法: pgo-tune -url <pprof-url> [-url <pprof-url-2>] [-out default.pgo]")
		fmt.Println("例: pgo-tune -url http://localhost:8080/debug/pprof/profile?seconds=5 -out app/default.pgo")
		os.Exit(1)
	}

	client := &http.Client{Timeout: timeout}
	var profiles []*profile.Profile

	for _, u := range urls {
		fmt.Printf("==> プロファイル収集中: %s\n", u)
		req, err := http.NewRequest(http.MethodGet, u, nil)
		if err != nil {
			fmt.Fprintf(os.Stderr, "エラー: リクエスト作成失敗 (%s): %v\n", u, err)
			continue
		}

		resp, err := client.Do(req)
		if err != nil {
			fmt.Fprintf(os.Stderr, "エラー: プロファイル取得失敗 (%s): %v\n", u, err)
			continue
		}

		if resp.StatusCode != http.StatusOK {
			body, _ := io.ReadAll(resp.Body)
			resp.Body.Close()
			fmt.Fprintf(os.Stderr, "エラー: HTTP %d (%s): %s\n", resp.StatusCode, u, string(body))
			continue
		}

		prof, err := profile.Parse(resp.Body)
		resp.Body.Close()
		if err != nil {
			fmt.Fprintf(os.Stderr, "エラー: プロファイルパース失敗 (%s): %v\n", u, err)
			continue
		}

		profiles = append(profiles, prof)
	}

	if len(profiles) == 0 {
		fmt.Fprintln(os.Stderr, "エラー: 有効なプロファイルを取得できませんでした")
		os.Exit(1)
	}

	var finalProf *profile.Profile
	if len(profiles) == 1 {
		finalProf = profiles[0]
	} else {
		fmt.Printf("==> %d 件のプロファイルをマージ中...\n", len(profiles))
		merged, err := profile.Merge(profiles)
		if err != nil {
			fmt.Fprintf(os.Stderr, "エラー: プロファイルマージ失敗: %v\n", err)
			os.Exit(1)
		}
		finalProf = merged
	}

	// Hot function summary
	printHotFunctions(finalProf, showTop)

	// Save to output file
	outFile, err := os.Create(outputPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "エラー: 出力ファイル作成失敗 (%s): %v\n", outputPath, err)
		os.Exit(1)
	}
	defer outFile.Close()

	if err := finalProf.Write(outFile); err != nil {
		fmt.Fprintf(os.Stderr, "エラー: プロファイル書き出し失敗: %v\n", err)
		os.Exit(1)
	}

	fileInfo, _ := outFile.Stat()
	fmt.Printf("\n✓ PGO プロファイルを正常に出力しました: %s (サイズ: %d bytes)\n", outputPath, fileInfo.Size())
	fmt.Println("次回ビルド時に `go build -pgo=auto` または指定パスで自動適用されます。")
}

func printHotFunctions(p *profile.Profile, topN int) {
	if topN <= 0 {
		return
	}

	funcSamples := make(map[string]int64)
	for _, s := range p.Sample {
		if len(s.Location) == 0 {
			continue
		}
		// Leaf function
		loc := s.Location[0]
		for _, line := range loc.Line {
			if line.Function != nil {
				funcSamples[line.Function.Name] += s.Value[len(s.Value)-1] // CPU count/time
			}
		}
	}

	type funcStat struct {
		Name  string
		Value int64
	}
	var stats []funcStat
	for name, val := range funcSamples {
		stats = append(stats, funcStat{Name: name, Value: val})
	}

	sort.Slice(stats, func(i, j int) bool {
		return stats[i].Value > stats[j].Value
	})

	fmt.Printf("\n--- 検出されたホットパス上位 %d 件 (PGO 最適化対象) ---\n", min(topN, len(stats)))
	for i := 0; i < min(topN, len(stats)); i++ {
		fmt.Printf("  #%d: %s (%d samples)\n", i+1, stats[i].Name, stats[i].Value)
	}
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}
