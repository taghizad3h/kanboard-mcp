"""Kanboard API client wrapper with error handling and retry logic."""

import time
from typing import Any, Dict, Optional
import logging

import kanboard

from .config import Config


logger = logging.getLogger(__name__)


class KanboardClientError(Exception):
    """Base exception for Kanboard client errors."""
    pass


class KanboardConnectionError(KanboardClientError):
    """Exception raised when connection to Kanboard fails."""
    pass


class KanboardAuthenticationError(KanboardClientError):
    """Exception raised when authentication fails."""
    pass


class KanboardAPIError(KanboardClientError):
    """Exception raised when API call fails."""
    pass


class KanboardClient:
    """Enhanced Kanboard client with error handling and retry logic."""
    
    def __init__(self, config: Config):
        """Initialize the Kanboard client with configuration."""
        self.config = config
        self._client: Optional[kanboard.Client] = None
        self._connected = False
        
    def _create_client(self) -> kanboard.Client:
        """Create a new Kanboard client instance."""
        try:
            client = kanboard.Client(
                url=self.config.kanboard.url,
                username=self.config.kanboard.username,
                password=self.config.kanboard.password,
                auth_header=self.config.kanboard.auth_header or 'Authorization',
                insecure=not self.config.kanboard.verify_ssl,
                timeout=self.config.kanboard.timeout,
            )
            return client
        except Exception as e:
            logger.error(f"Failed to create Kanboard client: {e}")
            raise KanboardConnectionError(f"Failed to create Kanboard client: {e}")
    
    def connect(self) -> None:
        """Connect to Kanboard and validate credentials."""
        if self._connected and self._client:
            return
        
        try:
            self._client = self._create_client()
            # Test connection by calling getMe
            result = self._client.get_me()
            if result is None:
                raise KanboardAuthenticationError("Authentication failed - invalid credentials")
            
            self._connected = True
            logger.info(f"Connected to Kanboard as user: {result.get('name', 'Unknown')}")
            
        except kanboard.ClientError as e:
            logger.error(f"Kanboard API error during connection: {e}")
            raise KanboardAuthenticationError(f"Authentication failed: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during connection: {e}")
            raise KanboardConnectionError(f"Connection failed: {e}")
    
    def disconnect(self) -> None:
        """Disconnect from Kanboard."""
        self._client = None
        self._connected = False
        logger.info("Disconnected from Kanboard")
    
    def is_connected(self) -> bool:
        """Check if client is connected to Kanboard."""
        return self._connected and self._client is not None
    
    # Kanboard errors that are deterministic: retrying cannot fix them.
    _FATAL_ERROR_PATTERNS = (
        "invalid params",
        "too many arguments",
        "missing argument",
        "wrong number of arguments",
        "unable to find the procedure",
        "method not found",
        "unauthorized",
        "forbidden",
        "authentication",
        "invalid credentials",
        "access denied",
    )

    def _execute_with_retry(self, method_name: str, **kwargs) -> Any:
        """Execute a Kanboard API method with retry logic.

        The underlying kanboard library only forwards keyword arguments to the
        JSON-RPC endpoint, so parameters must be passed by name and must match
        the Kanboard API procedure signatures exactly.
        """
        if not self.is_connected():
            self.connect()

        last_exception = None

        for attempt in range(self.config.server.max_retries + 1):
            try:
                if not self._client:
                    raise KanboardConnectionError("Client not connected")

                method = getattr(self._client, method_name)
                result = method(**kwargs)

                if self.config.server.debug:
                    logger.debug(f"API call {method_name} succeeded on attempt {attempt + 1}")

                return result

            except kanboard.ClientError as e:
                last_exception = e
                logger.warning(f"API error in {method_name} (attempt {attempt + 1}): {e}")

                message = str(e).lower()
                if any(pattern in message for pattern in self._FATAL_ERROR_PATTERNS):
                    raise KanboardAPIError(f"Kanboard API error in {method_name}: {e}")
            except Exception as e:
                last_exception = e
                logger.error(f"Unexpected error in {method_name} (attempt {attempt + 1}): {e}")

            # Wait before retrying (except on last attempt)
            if attempt < self.config.server.max_retries:
                time.sleep(self.config.server.retry_delay)

        # All retries exhausted
        if last_exception:
            if isinstance(last_exception, kanboard.ClientError):
                raise KanboardAPIError(f"API call {method_name} failed after {self.config.server.max_retries + 1} attempts: {last_exception}")
            raise KanboardClientError(f"Unexpected error in {method_name} after {self.config.server.max_retries + 1} attempts: {last_exception}")

        raise KanboardClientError(f"Method {method_name} failed after {self.config.server.max_retries + 1} attempts")

    def call_api(self, method_name: str, **kwargs) -> Any:
        """Call a Kanboard API method with error handling and retry logic.

        Args:
            method_name: Kanboard API method in snake_case (converted to camelCase
                by the underlying client).
            **kwargs: Named parameters matching the Kanboard procedure signature.
                Positional arguments are not supported: the underlying client
                would silently drop them and the server would reject the call.
        """
        try:
            return self._execute_with_retry(method_name, **kwargs)
        except (KanboardClientError, KanboardAPIError, KanboardAuthenticationError):
            raise
        except Exception as e:
            logger.error(f"Unexpected error calling {method_name}: {e}")
            raise KanboardClientError(f"Unexpected error: {e}")
    
    def test_connection(self) -> Dict[str, Any]:
        """Test connection to Kanboard and return user info."""
        try:
            result = self.call_api("get_me")
            return {
                "connected": True,
                "user": result,
                "server_url": self.config.kanboard.url,
                "username": self.config.kanboard.username,
            }
        except Exception as e:
            return {
                "connected": False,
                "error": str(e),
                "server_url": self.config.kanboard.url,
                "username": self.config.kanboard.username,
            }
    
    def get_server_info(self) -> Dict[str, Any]:
        """Get server information and capabilities."""
        try:
            user_info = self.call_api("get_me")
            version = self.call_api("get_version")
            
            return {
                "server_version": version,
                "user_info": user_info,
                "api_url": self.config.kanboard.url,
                "connected": True,
            }
        except Exception as e:
            return {
                "server_version": None,
                "user_info": None,
                "api_url": self.config.kanboard.url,
                "connected": False,
                "error": str(e),
            }
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()


def create_client(config: Config) -> KanboardClient:
    """Create a new Kanboard client instance."""
    return KanboardClient(config)