#!/usr/bin/env python3
"""Check Azure File Share for logs"""

from azure.storage.fileshare import ShareFileClient, ShareClient
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
file_share = os.getenv('AZURE_FILE_SHARE')
directory = os.getenv('AZURE_FILESHARE_DIRECTORY')
filename = os.getenv('AZURE_FILESHARE_FILENAME')

print(f'📁 Checking Azure File Share')
print(f'   Share: {file_share}')
print(f'   Directory: {directory}')
print(f'   Filename: {filename}')
print()

try:
    # Check if file exists
    file_path = f'{directory}/{filename}'
    file_client = ShareFileClient.from_connection_string(
        connection_string,
        share_name=file_share,
        file_path=file_path,
        connection_verify=False
    )
    
    # Try to get file properties - if it exists, this will succeed
    try:
        properties = file_client.get_file_properties()
        print(f'✓ Log file exists: {file_path}')
        print(f'  Size: {properties.size} bytes')
        print(f'  Last modified: {properties.last_modified}')
        
        # Download and show last few lines
        if properties.size > 0:
            download = file_client.download_file()
            content = download.readall().decode('utf-8')
            lines = content.strip().split('\n') if content.strip() else []
            print(f'  Total lines: {len(lines)}')
            
            if lines:
                print(f'\n📝 Total logs in Azure: {len(lines)}')
                print(f'\n⏰ Last 50 logs (most recent data inserted):')
                print('=' * 150)
                for i, line in enumerate(lines[-50:], len(lines)-49):
                    try:
                        import json
                        log_obj = json.loads(line)
                        timestamp = log_obj.get('timestamp', 'N/A')
                        level = log_obj.get('level', 'N/A')
                        logger = log_obj.get('logger', 'N/A')
                        phtn_agent_id = log_obj.get('phtn_agent_id', '')
                        message = log_obj.get('message', 'N/A')
                        
                        # Show phtn_agent_id if present
                        agent_info = f" | phtn_agent_id: {phtn_agent_id[:50]}..." if phtn_agent_id else ""
                        print(f'\n  [{i}] {timestamp} | [{level}] | {logger}{agent_info}')
                        print(f'      Message: {message}')
                    except:
                        print(f'  [{i}] {line}')
                print('\n' + '=' * 150)
            else:
                print('\n⚠️  File has no content')
        else:
            print('\n⚠️  File is empty (0 bytes)')
    except Exception as file_error:
        if 'ResourceNotFound' in str(type(file_error).__name__):
            print(f'✗ Log file does not exist: {file_path}')
            print('\n💡 The application may not have run yet or logging is not properly configured.')
        else:
            print(f'✗ Error accessing file: {file_error}')
        
except Exception as e:
    print(f'❌ Error: {e}')
    import traceback
    traceback.print_exc()
