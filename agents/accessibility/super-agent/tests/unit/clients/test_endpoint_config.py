import pytest

from clients.a2a_client import EndpointConfig, HealthCheckConfig


class TestEndpointConfig:

    def test_endpoint_config_defaults(self):
        config = EndpointConfig(url="http://agent:5000")
        assert config.path == "/rpc"
        assert config.method == "POST"
        assert config.type == "REST_API"
        assert config.timeout == 30

    def test_endpoint_config_from_dict(self):
        data = {
            "url": "http://agent:5000",
            "path": "/api/v1",
            "method": "PUT",
            "type": "GRPC",
            "timeout": 60000,
            "headers": {"X-Custom": "value"},
        }
        config = EndpointConfig.from_dict(data)
        assert config.url == "http://agent:5000"
        assert config.path == "/api/v1"
        assert config.method == "PUT"
        assert config.type == "GRPC"
        assert config.timeout == 60
        assert config.headers == {"X-Custom": "value"}


class TestHealthCheckConfig:

    def test_health_check_config_defaults(self):
        config = HealthCheckConfig()
        assert config.enabled is True
        assert config.endpoint == "/health"
        assert config.interval_seconds == 30
        assert config.timeout_seconds == 5
        assert config.failure_threshold == 3

    def test_health_check_config_disabled(self):
        config = HealthCheckConfig.from_dict(None)
        assert config.enabled is False

    def test_health_check_config_from_dict(self):
        data = {
            "enabled": True,
            "endpoint": "/status",
            "intervalSeconds": 15,
            "timeoutSeconds": 10,
            "failureThreshold": 5,
        }
        config = HealthCheckConfig.from_dict(data)
        assert config.enabled is True
        assert config.endpoint == "/status"
        assert config.interval_seconds == 15
        assert config.timeout_seconds == 10
        assert config.failure_threshold == 5
