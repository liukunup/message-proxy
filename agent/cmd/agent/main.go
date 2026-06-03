package main

import (
	"fmt"
	"os"
	"time"

	"github.com/message-proxy/agent/internal/api"
	"github.com/message-proxy/agent/internal/config"
	"github.com/message-proxy/agent/internal/poll"
)

func main() {
	cfg, err := config.Load("config.yaml")
	if err != nil {
		fmt.Fprintf(os.Stderr, "Failed to load config: %v\n", err)
		os.Exit(1)
	}

	client := api.NewClient(cfg.Server.URL, cfg.Agent.Key)

	// Register or verify agent ID
	agentID, err := client.Register(cfg.Agent)
	if err != nil {
		fmt.Fprintf(os.Stderr, "Failed to register: %v\n", err)
		os.Exit(1)
	}
	fmt.Printf("Agent ID: %s\n", agentID)

	// Start heartbeat goroutine
	go poll.HeartbeatLoop(client, agentID, time.Duration(cfg.Server.HeartbeatInterval)*time.Second)

	// Start polling loop
	poll.PollLoop(client, agentID, time.Duration(cfg.Server.PollTimeout)*time.Second)
}
