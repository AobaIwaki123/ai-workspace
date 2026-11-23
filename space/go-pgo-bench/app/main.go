package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	_ "net/http/pprof" // Standard pprof endpoints: /debug/pprof/...

	"github.com/AobaIwaki123/go-pgo-bench/app/service"
)

func main() {
	var port int
	flag.IntVar(&port, "port", 8080, "Port to listen on")
	flag.Parse()

	var processor service.DataProcessor = service.NewStandardProcessor()

	mux := http.NewServeMux()

	// Business endpoint
	mux.HandleFunc("POST /process", func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			http.Error(w, "failed to read body", http.StatusBadRequest)
			return
		}
		defer r.Body.Close()

		payload, err := service.DecodePayload(body)
		if err != nil {
			http.Error(w, "invalid JSON", http.StatusBadRequest)
			return
		}

		result, err := processor.Process(payload)
		if err != nil {
			http.Error(w, "process error", http.StatusInternalServerError)
			return
		}

		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(result)
	})

	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok"))
	})

	// Mount default pprof handlers onto the mux
	mux.Handle("/debug/pprof/", http.DefaultServeMux)

	addr := fmt.Sprintf(":%d", port)
	log.Printf("Starting PGO benchmark target server on %s", addr)
	if err := http.ListenAndServe(addr, mux); err != nil {
		log.Fatalf("server failed: %v", err)
	}
}
