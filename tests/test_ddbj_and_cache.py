"""
Unit and integration tests for DDBJ connector and the multi-level asynchronous cache.
"""

import pytest
import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.connectors.ddbj import ddbj, DDBJ_OFFLINE_BENCHMARKS
from app.connectors.registry import get_all_connector_statuses, ALL_CONNECTORS
from app.cache import AsyncCache, db_cache

client = TestClient(app)

@pytest.mark.anyio
async def test_ddbj_status():
    status = await ddbj.check_status()
    assert "status" in status
    assert status["name"] == "DDBJ (DNA Data Bank of Japan)"
    assert status["requires_auth"] is False
    assert status["requires_license"] is False

@pytest.mark.anyio
async def test_ddbj_get_entry_benchmark():
    res = await ddbj.get_entry("LC063688")
    assert res["found"] is True
    assert res["accession"] == "LC063688"
    assert "Agrobacterium radiobacter" in res["organism"]
    assert res["parsed"]["valid"] is True
    assert len(res["parsed"]["sequence"]) > 100

@pytest.mark.anyio
async def test_ddbj_search_entries():
    results = await ddbj.search_entries("organophosphorus hydrolase", limit=3)
    assert len(results) >= 1
    assert any("LC063688" in r["accession"] or "opdA" in r["title"].lower() for r in results)

def test_ddbj_fasta_parser_valid():
    sample_fasta = ">AB001564.1 Pseudomonas putida haloacetate dehalogenase\nATGAACATCCACCCGCTGCACACCGTG\nGCCACCGAACGCACCATCACCCTGGCCGAACTGGCCGACATC\n"
    parsed = ddbj.parse_fasta(sample_fasta)
    assert parsed["valid"] is True
    assert parsed["accession"] == "AB001564.1"
    assert len(parsed["sequence"]) == 69
    assert parsed["gc_content_percent"] > 50.0

def test_ddbj_fasta_parser_invalid():
    parsed = ddbj.parse_fasta("Not a valid fasta string")
    assert parsed["valid"] is False
    assert "error" in parsed

def test_ddbj_api_endpoints():
    # Test search endpoint
    search_resp = client.get("/api/engine/ddbj/search?query=lindane")
    assert search_resp.status_code == 200
    items = search_resp.json()
    assert isinstance(items, list)
    assert len(items) >= 1

    # Test entry endpoint
    entry_resp = client.get("/api/engine/ddbj/entry/LC063688?format=fasta")
    assert entry_resp.status_code == 200
    entry_data = entry_resp.json()
    assert entry_data["accession"] == "LC063688"
    assert entry_data["found"] is True

@pytest.mark.anyio
async def test_all_connectors_includes_ddbj():
    connector_names = [c.name for c in ALL_CONNECTORS]
    assert "DDBJ (DNA Data Bank of Japan)" in connector_names
    
    statuses = await get_all_connector_statuses()
    status_names = [s["name"] for s in statuses]
    assert "DDBJ (DNA Data Bank of Japan)" in status_names

@pytest.mark.anyio
async def test_async_cache_functionality():
    test_cache = AsyncCache(max_size=5, default_ttl_seconds=10.0)
    call_count = 0

    async def expensive_computation():
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.01)
        return {"data": 42}

    # First call - cache miss
    val1 = await test_cache.get_or_set("key1", expensive_computation)
    assert val1 == {"data": 42}
    assert call_count == 1
    assert test_cache.misses == 1
    assert test_cache.hits == 0

    # Second call - cache hit
    val2 = await test_cache.get_or_set("key1", expensive_computation)
    assert val2 == {"data": 42}
    assert call_count == 1
    assert test_cache.hits == 1

    # Request coalescing test: 5 concurrent calls for the same key
    tasks = [test_cache.get_or_set("key2", expensive_computation) for _ in range(5)]
    results = await asyncio.gather(*tasks)
    assert all(r == {"data": 42} for r in results)
    assert call_count == 2  # Only one additional call executed!
    assert test_cache.coalesced_hits == 4

    stats = test_cache.get_stats()
    assert stats["hits"] == 1
    assert stats["coalesced_hits"] == 4
    assert stats["hit_ratio_percent"] > 70.0

def test_cache_stats_endpoint():
    resp = client.get("/api/engine/cache/stats")
    assert resp.status_code == 200
    stats = resp.json()
    assert "hits" in stats
    assert "misses" in stats
    assert "hit_ratio_percent" in stats
