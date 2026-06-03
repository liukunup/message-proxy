package poll

import (
	"encoding/json"
	"fmt"
	"time"

	"github.com/message-proxy/agent/internal/api"
	"github.com/message-proxy/agent/internal/executor"
)

func HeartbeatLoop(client *api.Client, agentID string, interval time.Duration) {
	ticker := time.NewTicker(interval)
	for range ticker.C {
		messages, err := client.Heartbeat(agentID)
		if err != nil {
			fmt.Printf("Heartbeat failed: %v\n", err)
			continue
		}
		for _, msg := range messages {
			go handleMessage(client, agentID, msg)
		}
	}
}

func PollLoop(client *api.Client, agentID string, interval time.Duration) {
	for {
		messages, err := client.Poll(agentID, 30)
		if err != nil {
			fmt.Printf("Poll failed: %v\n", err)
		} else {
			for _, msg := range messages {
				go handleMessage(client, agentID, msg)
			}
		}
		time.Sleep(interval)
	}
}

func handleMessage(client *api.Client, agentID string, msg api.Message) {
	fmt.Printf("Received message: %s (type: %s)\n", msg.ID, msg.Type)

	switch msg.Type {
	case "agent_task":
		var payload map[string]interface{}
		if err := json.Unmarshal(msg.Payload, &payload); err == nil {
			execResult := executor.Execute(payload)
			client.ReportResult(agentID, msg.ID, execResult, true, false, "")
		}
	case "device_notification":
		fmt.Printf("Device notification received: %s\n", msg.Payload)
	}
}
