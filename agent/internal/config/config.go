package config

import (
	"os"

	"gopkg.in/yaml.v3"
)

type Config struct {
	Server   ServerConfig   `yaml:"server"`
	Agent    AgentConfig    `yaml:"agent"`
	Executor ExecutorConfig `yaml:"executor"`
}

type ServerConfig struct {
	URL               string `yaml:"url"`
	PollTimeout       int    `yaml:"poll_timeout"`
	HeartbeatInterval int    `yaml:"heartbeat_interval"`
}

type AgentConfig struct {
	ID           string   `yaml:"id"`
	Name         string   `yaml:"name"`
	Key          string   `yaml:"key"`
	Tags         []string `yaml:"tags"`
	Capabilities []string `yaml:"capabilities"`
}

type ExecutorConfig struct {
	HTTP  HTTPExecutorConfig  `yaml:"http"`
	Shell ShellExecutorConfig `yaml:"shell"`
}

type HTTPExecutorConfig struct {
	Timeout         int `yaml:"timeout"`
	MaxResponseSize int `yaml:"max_response_size"`
}

type ShellExecutorConfig struct {
	Timeout          int      `yaml:"timeout"`
	AllowedCommands  []string `yaml:"allowed_commands"`
	BlockedCommands  []string `yaml:"blocked_commands"`
}

func Load(path string) (*Config, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}

	var cfg Config
	if err := yaml.Unmarshal(data, &cfg); err != nil {
		return nil, err
	}

	// Set defaults
	if cfg.Server.PollTimeout == 0 {
		cfg.Server.PollTimeout = 30
	}
	if cfg.Server.HeartbeatInterval == 0 {
		cfg.Server.HeartbeatInterval = 60
	}

	return &cfg, nil
}
