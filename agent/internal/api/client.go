package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"time"

	"github.com/message-proxy/agent/internal/config"
)

type Client struct {
	baseURL string
	key     string
	http    *http.Client
}

type Message struct {
	ID         string          `json:"id"`
	Type       string          `json:"type"`
	SenderType string          `json:"sender_type"`
	SenderID   string          `json:"sender_id"`
	TargetType string          `json:"target_type"`
	TargetID   string          `json:"target_id"`
	Payload    json.RawMessage `json:"payload"`
	Status     string          `json:"status"`
}

func NewClient(baseURL, key string) *Client {
	return &Client{
		baseURL: baseURL,
		key:     key,
		http: &http.Client{
			Timeout: 60 * time.Second,
		},
	}
}

func (c *Client) Register(agentCfg config.AgentConfig) (string, error) {
	body, _ := json.Marshal(map[string]interface{}{
		"name":         agentCfg.Name,
		"key":          c.key,
		"tags":         agentCfg.Tags,
		"capabilities": agentCfg.Capabilities,
	})

	resp, err := c.http.Post(c.baseURL+"/api/agent/register", "application/json", bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	if resp.StatusCode != 201 {
		data, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("register failed: %d %s", resp.StatusCode, string(data))
	}

	var result struct {
		AgentID string `json:"agent_id"`
		Status  string `json:"status"`
	}
	json.NewDecoder(resp.Body).Decode(&result)
	return result.AgentID, nil
}

func (c *Client) Heartbeat(agentID string) ([]Message, error) {
	body, _ := json.Marshal(map[string]interface{}{
		"agent_id": agentID,
		"key":      c.key,
	})

	resp, err := c.http.Post(c.baseURL+"/api/agent/heartbeat", "application/json", bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("heartbeat failed: %d", resp.StatusCode)
	}

	var result struct {
		Status   string    `json:"status"`
		Messages []Message `json:"messages"`
	}
	json.NewDecoder(resp.Body).Decode(&result)
	return result.Messages, nil
}

func (c *Client) Poll(agentID string, timeout int) ([]Message, error) {
	body, _ := json.Marshal(map[string]interface{}{
		"agent_id": agentID,
		"key":      c.key,
		"timeout":  timeout,
	})

	resp, err := c.http.Post(c.baseURL+"/api/agent/poll", "application/json", bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("poll failed: %d", resp.StatusCode)
	}

	var result struct {
		Messages []Message `json:"messages"`
	}
	json.NewDecoder(resp.Body).Decode(&result)
	return result.Messages, nil
}

func (c *Client) ReportResult(agentID string, messageID string, result map[string]interface{}, success bool, pushToDevice bool, deviceID string) error {
	body, _ := json.Marshal(map[string]interface{}{
		"agent_id":       agentID,
		"key":            c.key,
		"message_id":     messageID,
		"result":         result,
		"success":        success,
		"push_to_device": pushToDevice,
		"device_id":      deviceID,
	})

	resp, err := c.http.Post(c.baseURL+"/api/agent/result", "application/json", bytes.NewReader(body))
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return fmt.Errorf("report result failed: %d", resp.StatusCode)
	}
	return nil
}
