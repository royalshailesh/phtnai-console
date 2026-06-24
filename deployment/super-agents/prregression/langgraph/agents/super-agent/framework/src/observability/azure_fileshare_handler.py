#!/usr/bin/env python3
"""
Azure File Share Logging Handler
Sends logs to Azure File Share for centralized storage and persistence
"""

import logging
import json
import threading
import time
import sys
from datetime import datetime
from typing import Optional
from azure.storage.fileshare import ShareFileClient, ShareDirectoryClient
from azure.core.exceptions import ResourceNotFoundError, ResourceExistsError

# Disable SSL warnings if needed
try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    pass

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    pass

# Suppress Azure SDK and urllib3 logging to prevent recursion loops
for logger_name in ['azure', 'azure.storage', 'azure.core', 'azure.core.pipeline', 'urllib3', 'urllib3.connectionpool']:
    logging.getLogger(logger_name).setLevel(logging.CRITICAL)
    logging.getLogger(logger_name).propagate = False


class AzureFileShareHandler(logging.Handler):
    """
    Custom logging handler that writes logs to Azure File Share
    
    Features:
    - Appends logs to a file in Azure File Share
    - Creates directory structure if it doesn't exist
    - Handles connection errors gracefully
    - Buffers logs for batch uploads (optional)
    """
    
    def __init__(
        self,
        connection_string: str,
        share_name: str,
        directory_name: str = "",
        file_name: str = "trace.log",
        buffer_size: int = 10,
        log_format: str = "json",
        ssl_verify: bool = False  # Default to False to match check_azure_logs.py behavior
    ):
        """
        Initialize Azure File Share logging handler
        
        Args:
            connection_string: Azure Storage connection string
            share_name: Name of the file share
            directory_name: Directory path within the share (optional)
            file_name: Name of the log file
            buffer_size: Number of log records to buffer before writing
            log_format: Format of logs ('json' or 'text')
            ssl_verify: Whether to verify SSL certificates (default: False, matches check_azure_logs.py)
        """
        super().__init__()
        
        self.connection_string = connection_string
        self.share_name = share_name
        self.directory_name = directory_name
        self.file_name = file_name
        self.buffer_size = buffer_size
        self.log_format = log_format
        self.ssl_verify = ssl_verify
        self.buffer = []
        self._initialization_error = None
        self._last_flush_error = None
        self._reinit_attempted = False
        self._flush_lock = threading.Lock()
        self._flush_thread = None
        self._stop_flush_thread = False
        self._flush_interval = 5  # Flush every 5 seconds if buffer has content
        
        # Initialize file client
        self._initialize_file_share()
        
        # Print initialization status to stderr for debugging
        if self._initialization_error:
            print(f"[AzureHandler] Initialization completed with errors: {self._initialization_error}", file=sys.stderr)
        else:
            print(f"[AzureHandler] Initialization successful: {self.share_name}/{self.directory_name}/{self.file_name}", file=sys.stderr)
        
        # Start periodic flush thread
        self._start_periodic_flush()
        
    def _initialize_file_share(self):
        """Initialize file share and create directory structure if needed"""
        self._initialization_error = None
        try:
            # Create directory if it doesn't exist
            if self.directory_name:
                directory_client = ShareDirectoryClient.from_connection_string(
                    conn_str=self.connection_string,
                    share_name=self.share_name,
                    directory_path=self.directory_name,
                    connection_verify=self.ssl_verify  # Use ssl_verify setting
                )
                
                try:
                    directory_client.create_directory()
                    # Silent initialization - avoid logging recursion
                except ResourceExistsError:
                    # Directory already exists - this is fine
                    pass
                except Exception as e:
                    # Store error for later reference but don't log (to avoid recursion)
                    self._initialization_error = f"Directory creation error: {str(e)}"
                    # Print to stderr for debugging (doesn't cause recursion)
                    print(f"[AzureHandler] Directory creation error (may be OK if exists): {str(e)}", file=sys.stderr)
                    # Try to continue anyway - directory might exist
                    pass
            
            # Get file client
            file_path = f"{self.directory_name}/{self.file_name}" if self.directory_name else self.file_name
            self.file_client = ShareFileClient.from_connection_string(
                conn_str=self.connection_string,
                share_name=self.share_name,
                file_path=file_path,
                connection_verify=self.ssl_verify  # Use ssl_verify setting
            )
            
            # Create file if it doesn't exist
            try:
                file_exists = self.file_client.exists()
                if not file_exists:
                    self.file_client.create_file(size=0)
                    print(f"[AzureHandler] Created new log file: {file_path}", file=sys.stderr)
                else:
                    print(f"[AzureHandler] Log file already exists: {file_path}", file=sys.stderr)
            except Exception as e:
                # Store error but try to continue
                if not self._initialization_error:
                    self._initialization_error = f"File creation error: {str(e)}"
                print(f"[AzureHandler] File creation error (may be OK if exists): {str(e)}", file=sys.stderr)
                pass
                
        except Exception as e:
            # Store initialization error for debugging
            self._initialization_error = f"Initialization error: {str(e)}"
            # Print to stderr for debugging (doesn't cause recursion)
            print(f"[AzureHandler] Initialization error: {str(e)}", file=sys.stderr)
            import traceback
            traceback.print_exc(file=sys.stderr)
            # The handler will fail gracefully during emit if Azure is not accessible
            pass
    
    def emit(self, record: logging.LogRecord):
        """
        Emit a log record to Azure File Share
        
        Args:
            record: LogRecord to emit
        """
        try:
            # Check if initialization failed
            if hasattr(self, '_initialization_error') and self._initialization_error:
                # Try to reinitialize once
                if not hasattr(self, '_reinit_attempted'):
                    self._reinit_attempted = True
                    self._initialize_file_share()
                    # If still has error, skip this log entry
                    if hasattr(self, '_initialization_error') and self._initialization_error:
                        return
            
            # Format the log record
            log_entry = self.format_log(record)
            
            # Add to buffer
            self.buffer.append(log_entry)
            
            # Flush if buffer is full
            if len(self.buffer) >= self.buffer_size:
                self.flush()
                
        except Exception as e:
            # Do NOT use logging.error() here - it causes recursion!
            # Use handleError which is the proper way to handle errors in logging handlers
            self.handleError(record)
    
    def format_log(self, record: logging.LogRecord) -> str:
        """
        Format log record based on configured format
        
        Args:
            record: LogRecord to format
            
        Returns:
            Formatted log string
        """
        if self.log_format == "json":
            log_dict = {
                "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "module": record.module,
                "function": record.funcName,
                "line": record.lineno,
            }
            
            # Add exception info if present
            if record.exc_info:
                log_dict["exception"] = self.formatException(record.exc_info)
            
            # Add correlation and tracing fields
            correlation_fields = [
                'phtn_agent_id', 'correlation_id', 'request_id', 'trace_id', 
                'span_id', 'agent_id', 'workflow_id', 'session_id'
            ]
            for field in correlation_fields:
                if hasattr(record, field):
                    log_dict[field] = getattr(record, field)
            
            return json.dumps(log_dict) + "\n"
        else:
            # Text format
            return self.format(record) + "\n"
    
    def _start_periodic_flush(self):
        """Start background thread to periodically flush logs"""
        def periodic_flush():
            while not self._stop_flush_thread:
                time.sleep(self._flush_interval)
                if self.buffer:
                    try:
                        self.flush()
                    except Exception:
                        # Ignore errors in background thread to avoid recursion
                        pass
        
        self._flush_thread = threading.Thread(target=periodic_flush, daemon=True)
        self._flush_thread.start()
    
    def get_status(self):
        """Get handler status for debugging"""
        return {
            "initialized": hasattr(self, 'file_client') and self.file_client is not None,
            "initialization_error": getattr(self, '_initialization_error', None),
            "last_flush_error": getattr(self, '_last_flush_error', None),
            "buffer_size": len(self.buffer),
            "buffer_capacity": self.buffer_size,
            "ssl_verify": self.ssl_verify,
            "share_name": self.share_name,
            "directory_name": self.directory_name,
            "file_name": self.file_name
        }
    
    def flush(self):
        """Flush buffered logs to Azure File Share"""
        # Check if file client is initialized
        if not hasattr(self, 'file_client') or self.file_client is None:
            # Try to reinitialize
            if not hasattr(self, '_reinit_attempted') or not self._reinit_attempted:
                self._reinit_attempted = True
                self._initialize_file_share()
            # If still not initialized, skip flush
            if not hasattr(self, 'file_client') or self.file_client is None:
                return
        
        # Use lock to prevent concurrent flushes
        with self._flush_lock:
            if not self.buffer:
                return
            
            try:
                # Suppress Azure SDK logging during flush to prevent recursion
                import logging as logging_module
                azure_logger = logging_module.getLogger("azure")
                old_level = azure_logger.level
                azure_logger.setLevel(logging_module.CRITICAL)
                
                try:
                    # Combine all buffered logs
                    log_content = "".join(self.buffer)
                    log_bytes = log_content.encode('utf-8')
                    new_content_size = len(log_bytes)
                    
                    # Get current file size or create file if it doesn't exist
                    try:
                        properties = self.file_client.get_file_properties()
                        current_size = properties.size
                        print(f"[AzureHandler] File exists, current size: {current_size} bytes", file=sys.stderr)
                    except ResourceNotFoundError:
                        # File doesn't exist, create it
                        print(f"[AzureHandler] File doesn't exist, creating new file", file=sys.stderr)
                        try:
                            self.file_client.create_file(size=new_content_size)
                            current_size = 0
                        except Exception as create_error:
                            # File might have been created by another process, try to get properties again
                            print(f"[AzureHandler] File creation failed, trying to get properties: {create_error}", file=sys.stderr)
                            try:
                                properties = self.file_client.get_file_properties()
                                current_size = properties.size
                            except:
                                # If still fails, create with size 0 and we'll append
                                self.file_client.create_file(size=0)
                                current_size = 0
                    
                    # Calculate new total size
                    new_total_size = current_size + new_content_size
                    
                    # Resize file to accommodate new content
                    print(f"[AzureHandler] Resizing file from {current_size} to {new_total_size} bytes", file=sys.stderr)
                    self.file_client.resize_file(new_total_size)
                    
                    # Append logs at the end of the file using upload_range
                    print(f"[AzureHandler] Uploading {new_content_size} bytes at offset {current_size}", file=sys.stderr)
                    self.file_client.upload_range(
                        data=log_bytes,
                        offset=current_size,
                        length=new_content_size
                    )
                    
                    # Clear buffer - do NOT log here to avoid recursion
                    self.buffer = []
                    self._last_flush_error = None  # Clear error on success
                    # Print success to stderr for debugging (doesn't cause recursion)
                    print(f"[AzureHandler] Successfully flushed {new_content_size} bytes to Azure File Share", file=sys.stderr)
                    
                finally:
                    # Restore original logging level
                    azure_logger.setLevel(old_level)
                
            except Exception as e:
                # Do NOT use logging.error() here - it causes recursion!
                # Store error for debugging but keep buffer for retry on next flush
                self._last_flush_error = str(e)
                # Print to stderr for debugging (doesn't cause recursion)
                print(f"[AzureHandler] Flush error: {str(e)}", file=sys.stderr)
                import traceback
                traceback.print_exc(file=sys.stderr)
                # Don't clear buffer - will retry on next flush
                pass
    
    def close(self):
        """Close handler and flush remaining logs"""
        # Stop periodic flush thread
        self._stop_flush_thread = True
        if self._flush_thread and self._flush_thread.is_alive():
            self._flush_thread.join(timeout=2)  # Wait up to 2 seconds for thread to stop
        
        # Final flush
        try:
            self.flush()
        finally:
            super().close()


def get_azure_fileshare_handler(
    connection_string: str,
    share_name: str,
    directory_name: str = "",
    file_name: str = "trace.log",
    buffer_size: int = 10,
    log_format: str = "json",
    ssl_verify: bool = False,  # Default to False to match check_azure_logs.py behavior
    level: int = logging.INFO
) -> AzureFileShareHandler:
    """
    Factory function to create and configure Azure File Share handler
    
    Args:
        connection_string: Azure Storage connection string
        share_name: Name of the file share
        directory_name: Directory path within the share
        file_name: Name of the log file
        buffer_size: Number of log records to buffer
        log_format: Format of logs ('json' or 'text')
        ssl_verify: Whether to verify SSL certificates (default: True)
        level: Logging level
        
    Returns:
        Configured AzureFileShareHandler instance
        
    Usage:
        handler = get_azure_fileshare_handler(
            connection_string=os.getenv('AZURE_STORAGE_CONNECTION_STRING'),
            share_name='fs-dev-app-logs',
            directory_name='super_agent',
            file_name='trace.log',
            ssl_verify=False  # For development
        )
        logger = logging.getLogger()
        logger.addHandler(handler)
    """
    handler = AzureFileShareHandler(
        connection_string=connection_string,
        share_name=share_name,
        directory_name=directory_name,
        file_name=file_name,
        buffer_size=buffer_size,
        log_format=log_format,
        ssl_verify=ssl_verify
    )
    handler.setLevel(level)
    
    # Set formatter
    if log_format == "text":
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
    
    return handler
