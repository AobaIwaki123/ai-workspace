package service

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strings"
)

// DataProcessor is an interface to demonstrate PGO's devirtualization.
type DataProcessor interface {
	Process(payload *Payload) (*ProcessedResult, error)
}

type Payload struct {
	ID        string   `json:"id"`
	Title     string   `json:"title"`
	Tags      []string `json:"tags"`
	Values    []int    `json:"values"`
	Transform string   `json:"transform"`
}

type ProcessedResult struct {
	ID        string `json:"id"`
	Checksum  string `json:"checksum"`
	Score     int    `json:"score"`
	TagSummary string `json:"tag_summary"`
}

// StandardProcessor is the primary hot implementation.
type StandardProcessor struct{}

func NewStandardProcessor() DataProcessor {
	return &StandardProcessor{}
}

// Process executes computation heavy tasks suitable for profiling.
func (p *StandardProcessor) Process(payload *Payload) (*ProcessedResult, error) {
	if payload == nil {
		return nil, fmt.Errorf("payload is nil")
	}

	score := calculateScore(payload.Values)
	summary := formatTags(payload.Tags)
	checksum := computeChecksum(payload.ID, payload.Title, summary, score)

	return &ProcessedResult{
		ID:         payload.ID,
		Checksum:   checksum,
		Score:      score,
		TagSummary: summary,
	}, nil
}

// computeChecksum is an inline candidate with multiple calls.
func computeChecksum(id, title, summary string, score int) string {
	raw := fmt.Sprintf("%s:%s:%s:%d", id, title, summary, score)
	h := sha256.Sum256([]byte(raw))
	return hex.EncodeToString(h[:])
}

// calculateScore exercises loop computation and branching.
func calculateScore(values []int) int {
	total := 0
	for _, v := range values {
		if v%2 == 0 {
			total += v * 3
		} else {
			total += v * 2
		}
	}
	return total
}

// formatTags exercises string operations and slice allocations.
func formatTags(tags []string) string {
	var b strings.Builder
	for i, tag := range tags {
		if i > 0 {
			b.WriteString("|")
		}
		b.WriteString(strings.ToUpper(tag))
	}
	return b.String()
}

// Helper function to decode request JSON
func DecodePayload(data []byte) (*Payload, error) {
	var p Payload
	if err := json.Unmarshal(data, &p); err != nil {
		return nil, err
	}
	return &p, nil
}
