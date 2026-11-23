package service

import (
	"testing"
)

var samplePayload = &Payload{
	ID:        "item-12345",
	Title:     "Sample processing benchmark title for PGO profiling",
	Tags:      []string{"k8s", "golang", "pgo", "optimization", "runtime", "cloud-native"},
	Values:    []int{12, 45, 78, 23, 90, 104, 33, 56, 89, 120, 345, 678},
	Transform: "upper",
}

func TestStandardProcessor_Process(t *testing.T) {
	proc := NewStandardProcessor()
	res, err := proc.Process(samplePayload)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if res.ID != "item-12345" {
		t.Errorf("expected ID item-12345, got %s", res.ID)
	}
	if res.Score == 0 {
		t.Errorf("expected non-zero score")
	}
	if len(res.Checksum) != 64 {
		t.Errorf("expected 64-char sha256 checksum, got %d", len(res.Checksum))
	}
}

// BenchmarkProcessDirect benchmarks direct implementation calls.
func BenchmarkProcessDirect(b *testing.B) {
	proc := &StandardProcessor{}
	b.ResetTimer()
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		_, _ = proc.Process(samplePayload)
	}
}

// BenchmarkProcessInterface benchmarks interface calls (exercises devirtualization).
func BenchmarkProcessInterface(b *testing.B) {
	var proc DataProcessor = NewStandardProcessor()
	b.ResetTimer()
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		_, _ = proc.Process(samplePayload)
	}
}
