"""Manual loopback smoke test from a foreground world, with no game input."""
import asyncio
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


async def probe(connection):
    headers = {'Authorization': 'Bearer ' + connection['token']}
    async with httpx2.AsyncClient(headers=headers, trust_env=False) as http:
        async with Client(streamable_http_client(connection['url'], http_client=http)) as client:
            tools = await client.list_tools()
            print('MCP handshake', len(tools.tools))
            tasks = (await client.call_tool('list_tasks')).structured_content['result']
            daily, = [t for t in tasks if t['task_id'].endswith('.DailyTask')]
            assert not any(t['enabled'] for t in tasks)
            source = f"""from src.macos_daily import world
from importlib.metadata import version
task = get_task({daily['task_id']!r})
self.next_frame()
target = self.executor.device_manager.window_target
assert target.is_foreground() and world(task)
assert self.frame.shape[:2] == (1080,1920)
(version('ok-script'),target.process_id,target.window_id,self.frame.shape,world(task))
"""
            result = await client.call_tool('run_code', {'source': source})
            run_id = result.structured_content['run_id']
            while True:
                status = await client.call_tool('get_run_status', {'run_id': run_id})
                state = status.structured_content
                if state['state'] in ('succeeded', 'failed', 'cancelled'):
                    print('MCP world', state['state'], state.get('result'), state.get('error'))
                    assert state['state'] == 'succeeded'
                    break
                await asyncio.sleep(.2)
            reply = await client.call_tool('exit_process', {'reason': 'Finished read-only Mac world probe'})
            assert reply.structured_content['pid'] == connection['pid']


def main():
    path = Path('logs/mcp/connection.json')
    process = subprocess.Popen([sys.executable, '-B', 'main.py', 'mcp'])
    port = None
    try:
        end = time.monotonic() + 25
        while process.poll() is None and time.monotonic() < end:
            if path.exists():
                data = json.loads(path.read_text())
                if data['pid'] == process.pid:
                    break
            time.sleep(.2)
        else:
            raise RuntimeError('MCP did not start')
        url = urlsplit(data['url'])
        assert url.hostname == '127.0.0.1' and url.scheme == 'http'
        port = url.port
        print('MCP loopback', process.pid, port)
        asyncio.run(asyncio.wait_for(probe(data), 40))
        assert process.wait(timeout=12) == 0
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        if port:
            with socket.socket() as sock:
                assert sock.connect_ex(('127.0.0.1', port)) != 0
            print('MCP shutdown', process.returncode, 'port closed')
            if path.exists() and json.loads(path.read_text()) == data:
                path.unlink()


if __name__ == '__main__':
    main()
