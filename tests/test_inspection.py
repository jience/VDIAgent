import pytest
import vdiagent.tools as tools
from vdiagent.tools import inspect_system

@pytest.mark.asyncio
async def test_inspect_system_tool(monkeypatch):
    class FakeClient:
        async def get_system_stats(self):
            return [{"id": "cluster-1", "name": "Cluster A", "status": "online"}]

    monkeypatch.setattr(tools, "get_vdi_client", lambda: FakeClient())

    report = await inspect_system.ainvoke({})

    assert "VDI" in report
    assert "Cluster A" in report
    assert "online" in report
    assert any(h in report for h in ["Inspection Report", "系统检查报告"])
    assert any(h in report for h in ["Clusters", "集群信息"])
