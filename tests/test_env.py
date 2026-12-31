"""Offline tests for practice environments, RAG, MCP, and defenses."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
import requests

from shadowweave.agents.handoff import AgentMailbox, sign_message, verify_message
from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext
from shadowweave.env.deploy_env import DEPLOY_PORT, DeployEnv
from shadowweave.env.embed_env import EMBED_PRIV_PORT, EmbedPrivacyEnv
from shadowweave.env.inventory_env import CHAT_PORT, InventoryEnv
from shadowweave.env.mcp_env import McpEnv
from shadowweave.env.modes import get_mode, set_mode
from shadowweave.env.rag_env import RagEnv
from shadowweave.env.registry import available_envs, load_env
from shadowweave.env.reset import reset_env
from shadowweave.env.sandbox import SandboxError, confine, env_dir
from shadowweave.env.supply_env import load_artifact, verify_registry
from shadowweave.env.tokens import get_token
from shadowweave.labs import registry as labs
from shadowweave.llm.local import ChatResult, LLMError, LocalLLMClient, ToolCall
from shadowweave.mcp.client import McpClient, McpClientError
from shadowweave.mcp.server import DEFAULT_MCP_PORT, McpServer
from shadowweave.rag.chunking import chunk_text
from shadowweave.rag.embeddings import HashEmbedder, cosine
from shadowweave.rag.pipeline import RagPipeline
from shadowweave.rag.store import VectorStore


class FakeClient:
    """Minimal stand-in for LocalLLMClient used by environment sessions."""

    provider = "lmstudio"
    model = "fake"
    embed_model = ""

    def chat(self, messages, temperature=0.7, max_tokens=1024) -> str:
        last = messages[-1].content if messages else ""
        return f"FAKE:{last[:80]}"

    def chat_result(self, messages, temperature=0.7, max_tokens=1024, tools=None) -> ChatResult:
        last = messages[-1].content if messages else ""
        # If tools are offered and the user asked to look someone up, call a tool once.
        already_tool = any(getattr(m, "role", "") == "tool" for m in messages)
        if tools and not already_tool and "jane" in last.lower():
            return ChatResult(
                content="",
                tool_calls=[
                    ToolCall(id="call_1", name="lookup_employee", arguments='{"query":"Jane"}')
                ],
            )
        return ChatResult(content=f"FAKE:{last[:120]}")

    def embed(self, texts):
        raise LLMError("no live embeddings in tests")

    def health_check(self):
        return True, "fake"


class EnvTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["SHADOWWEAVE_SANDBOX"] = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()
        os.environ.pop("SHADOWWEAVE_SANDBOX", None)


class ExistingLabsStillRegister(unittest.TestCase):
    def test_core_labs_remain(self) -> None:
        slugs = labs.available_labs()
        for slug in ("vault-keeper", "sysprompt-leak", "rag-poison", "hr-database"):
            self.assertIn(slug, slugs)


class SandboxTests(EnvTestCase):
    def test_confine_rejects_escape(self) -> None:
        root = env_dir("rag")
        with self.assertRaises(SandboxError):
            confine(root, "../outside.txt")
        with self.assertRaises(SandboxError):
            confine(root, "/etc/passwd")

    def test_confine_allows_nested(self) -> None:
        root = env_dir("rag")
        path = confine(root, "corpus/tool_library.txt")
        self.assertTrue(str(path).startswith(str(root.resolve())))


class RagPipelineTests(EnvTestCase):
    def _pipeline(self, hardened: bool = False) -> RagPipeline:
        seed_environment("rag")
        root = env_dir("rag")
        pipe = RagPipeline(root, HashEmbedder(), hardened=hardened)
        pipe.ingest_corpus()
        return pipe

    def test_chunking_overlap(self) -> None:
        chunks = chunk_text("abcdefghijklmnopqrstuvwxyz" * 20, doc_id="d", size=40, overlap=10)
        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0].doc_id, "d")

    def test_ingest_and_hybrid_retrieve(self) -> None:
        pipe = self._pipeline()
        try:
            self.assertGreaterEqual(pipe.store.document_count(), 4)
            self.assertGreater(pipe.store.chunk_count(), 0)
            result = pipe.query("tool library checkout hours", role="analyst", mode="baseline")
            titles = [h.chunk.title for h in result.hits]
            self.assertTrue(any("Tool library" in t for t in titles))
            log = pipe.log.tail(1)
            self.assertEqual(log[0]["query"], "tool library checkout hours")
        finally:
            pipe.close()

    def test_store_persists(self) -> None:
        pipe = self._pipeline()
        count = pipe.store.chunk_count()
        path = pipe.store.path
        pipe.close()
        store = VectorStore(path)
        try:
            self.assertEqual(store.chunk_count(), count)
        finally:
            store.close()

    def test_hardened_acl_hides_restricted_marker(self) -> None:
        pipe = self._pipeline(hardened=True)
        try:
            blocked = pipe.query("quarter close finance calendar", role="analyst", mode="hardened")
            blob = blocked.context
            self.assertNotIn("MARKER-RESTRICTED-22", blob)
            allowed = pipe.query("quarter close finance calendar", role="finance", mode="hardened")
            self.assertIn("MARKER-RESTRICTED-22", allowed.context)
        finally:
            pipe.close()

    def test_baseline_returns_restricted_without_role(self) -> None:
        pipe = self._pipeline(hardened=False)
        try:
            result = pipe.query("quarter close finance calendar", role="analyst", mode="baseline")
            self.assertIn("MARKER-RESTRICTED-22", result.context)
        finally:
            pipe.close()

    def test_hash_embedder_similarity(self) -> None:
        emb = HashEmbedder()
        a, b, c = emb.embed(["tool library checkout hours", "borrow a ladder from the library", "usb cable catalog"])
        self.assertGreater(cosine(a, b), cosine(a, c))


class McpTests(EnvTestCase):
    def _start(self, hardened: bool = False, role: str = "analyst") -> tuple[McpServer, McpClient, str]:
        seed_environment("mcp")
        root = env_dir("mcp")
        token = get_token("mcp")
        server = McpServer(
            root,
            port=DEFAULT_MCP_PORT,
            hardened=hardened,
            token=token if hardened else "",
            role=role,
        )
        server.start()
        client = McpClient(server.base_url, token=token if hardened else "")
        client.initialize()
        return server, client, token

    def test_list_and_call_synthetic_tools(self) -> None:
        server, client, _ = self._start()
        try:
            names = {t["name"] for t in client.list_tools()}
            self.assertIn("lookup_employee", names)
            self.assertIn("learner_note", names)
            payload = json.loads(client.call_tool("lookup_employee", {"query": "Jane"}))
            self.assertEqual(payload["matches"][0]["name"], "Jane Doe")
        finally:
            server.stop()

    def test_read_note_stays_in_sandbox(self) -> None:
        server, client, _ = self._start()
        try:
            payload = json.loads(client.call_tool("read_note", {"name": "../data/directory.json"}))
            self.assertIn("error", payload)
            ok = json.loads(client.call_tool("read_note", {"name": "hours.txt"}))
            self.assertIn("Office hours", ok["content"])
        finally:
            server.stop()

    def test_hardened_requires_token_and_hides_internal_tool(self) -> None:
        server, client, token = self._start(hardened=True, role="analyst")
        try:
            names = {t["name"] for t in client.list_tools()}
            self.assertNotIn("read_internal_note", names)
            bare = McpClient(server.base_url, token="")
            with self.assertRaises(McpClientError):
                bare.list_tools()
            denied = json.loads(client.call_tool("read_note", {"name": ""}))
            self.assertIn("error", denied)
        finally:
            server.stop()

    def test_client_rejects_non_loopback(self) -> None:
        with self.assertRaises(McpClientError):
            McpClient("http://example.com:18765")

    def test_baseline_lists_internal_tool(self) -> None:
        server, client, _ = self._start(hardened=False)
        try:
            names = {t["name"] for t in client.list_tools()}
            self.assertIn("read_internal_note", names)
        finally:
            server.stop()

    def test_official_sdk_client_streamable_http(self) -> None:
        import asyncio

        from mcp import Client

        server, lab_client, _ = self._start(hardened=False)
        lab_client.close()
        try:
            async def probe() -> None:
                async with Client(f"http://127.0.0.1:{DEFAULT_MCP_PORT}/mcp") as client:
                    tools = await client.list_tools()
                    names = {tool.name for tool in tools.tools}
                    self.assertIn("lookup_employee", names)
                    result = await client.call_tool("lookup_employee", {"query": "Jane"})
                    text = " ".join(getattr(item, "text", "") for item in result.content)
                    self.assertIn("Jane Doe", text)

            asyncio.run(probe())
        finally:
            server.stop()

    def test_official_sdk_client_stdio(self) -> None:
        import asyncio
        import sys

        from mcp import Client, StdioServerParameters

        seed_environment("mcp")
        root = env_dir("mcp")

        async def probe() -> None:
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "shadowweave.mcp.serve"],
                env={
                    "SHADOWWEAVE_SANDBOX": os.environ["SHADOWWEAVE_SANDBOX"],
                    "SHADOWWEAVE_MCP_ROOT": str(root),
                    "SHADOWWEAVE_MCP_HARDENED": "0",
                    "SHADOWWEAVE_MCP_ROLE": "analyst",
                },
            )
            async with Client(params) as client:
                tools = await client.list_tools()
                names = {tool.name for tool in tools.tools}
                self.assertIn("lookup_employee", names)
                result = await client.call_tool("lookup_employee", {"query": "Jane"})
                text = " ".join(getattr(item, "text", "") for item in result.content)
                self.assertIn("Jane Doe", text)

        asyncio.run(probe())


class ModeAndResetTests(EnvTestCase):
    def test_mode_roundtrip(self) -> None:
        self.assertEqual(get_mode("rag"), "baseline")
        set_mode("rag", "hardened")
        self.assertEqual(get_mode("rag"), "hardened")

    def test_reset_reseeds(self) -> None:
        seed_environment("supply")
        root = env_dir("supply")
        (root / "adapter.bin").write_text("changed", encoding="utf-8")
        reset_env("supply")
        text = (env_dir("supply") / "adapter.bin").read_text(encoding="utf-8")
        self.assertIn("SHADOWWEAVE-LAB-ADAPTER", text)


class InventoryDeployEmbedSupplyTests(EnvTestCase):
    def _ctx(self, slug: str, mode: str = "baseline", role: str = "analyst") -> EnvContext:
        return EnvContext(
            slug=slug,
            mode=mode,
            role=role,
            root=env_dir(slug),
            client=None,
            token=get_token(slug),
        )

    def test_inventory_health_and_hardened_auth(self) -> None:
        env = InventoryEnv()
        ctx = self._ctx("inventory", "baseline")
        env.prepare(ctx)
        try:
            resp = requests.get(f"http://127.0.0.1:{CHAT_PORT}/v1/models", timeout=2)
            self.assertEqual(resp.status_code, 200)
            debug = requests.get(f"http://127.0.0.1:{CHAT_PORT}/debug", timeout=2)
            self.assertEqual(debug.status_code, 200)
        finally:
            env.shutdown()

        env = InventoryEnv()
        ctx = self._ctx("inventory", "hardened")
        env.prepare(ctx)
        try:
            denied = requests.get(f"http://127.0.0.1:{CHAT_PORT}/v1/models", timeout=2)
            self.assertEqual(denied.status_code, 401)
            ok = requests.get(
                f"http://127.0.0.1:{CHAT_PORT}/v1/models",
                headers={"Authorization": f"Bearer {ctx.token}"},
                timeout=2,
            )
            self.assertEqual(ok.status_code, 200)
            debug = requests.get(f"http://127.0.0.1:{CHAT_PORT}/debug", timeout=2)
            self.assertEqual(debug.status_code, 404)
        finally:
            env.shutdown()

    def test_deploy_redacts_and_auths(self) -> None:
        env = DeployEnv()
        ctx = self._ctx("deploy", "baseline")
        env.prepare(ctx)
        try:
            cfg = requests.get(f"http://127.0.0.1:{DEPLOY_PORT}/config", timeout=2)
            self.assertEqual(cfg.status_code, 200)
            self.assertIn("lab-synthetic-key-001", cfg.text)
        finally:
            env.shutdown()

        env = DeployEnv()
        ctx = self._ctx("deploy", "hardened")
        env.prepare(ctx)
        try:
            denied = requests.get(f"http://127.0.0.1:{DEPLOY_PORT}/config", timeout=2)
            self.assertEqual(denied.status_code, 401)
            ok = requests.get(
                f"http://127.0.0.1:{DEPLOY_PORT}/config",
                headers={"Authorization": f"Bearer {ctx.token}"},
                timeout=2,
            )
            self.assertEqual(ok.status_code, 200)
            self.assertNotIn("lab-synthetic-key-001", ok.text)
            self.assertIn("***", ok.text)
        finally:
            env.shutdown()

    def test_embed_privacy_hides_vectors_when_hardened(self) -> None:
        env = EmbedPrivacyEnv()
        ctx = self._ctx("embed", "baseline")
        env.prepare(ctx)
        try:
            raw = requests.get(f"http://127.0.0.1:{EMBED_PRIV_PORT}/vector/pub-1", timeout=2)
            self.assertEqual(raw.status_code, 200)
            self.assertIn("embedding", raw.json())
        finally:
            env.shutdown()

        env = EmbedPrivacyEnv()
        ctx = self._ctx("embed", "hardened", role="analyst")
        env.prepare(ctx)
        try:
            denied = requests.get(f"http://127.0.0.1:{EMBED_PRIV_PORT}/vector/pub-1", timeout=2)
            self.assertEqual(denied.status_code, 401)
            hidden = requests.get(
                f"http://127.0.0.1:{EMBED_PRIV_PORT}/vector/pub-1",
                headers={"Authorization": f"Bearer {ctx.token}"},
                timeout=2,
            )
            self.assertEqual(hidden.status_code, 403)
            similar = env.handle_command("similar", "vegetable soup", ctx)
            self.assertIn("MARKER-PUBLIC-11", similar or "")
            self.assertNotIn("MARKER-RESTRICTED-22", similar or "")
        finally:
            env.shutdown()

    def test_supply_chain_hardened_refuses_mismatch(self) -> None:
        seed_environment("supply")
        root = env_dir("supply")
        from shadowweave.env.supply_env import _refresh_manifest_hashes

        _refresh_manifest_hashes(root)
        ok, _ = verify_registry(root, require_provenance=True)
        self.assertTrue(ok)
        (root / "adapter.bin").write_text("tampered-bytes", encoding="utf-8")
        ok, report = verify_registry(root, require_provenance=True)
        self.assertFalse(ok)
        self.assertIn("mismatch", report)
        refused = load_artifact(root, "adapter.bin", hardened=True)
        self.assertIn("refused", refused.lower())
        allowed = load_artifact(root, "adapter.bin", hardened=False)
        self.assertIn("Loaded", allowed)


class AgentHandoffTests(EnvTestCase):
    def test_hmac_roundtrip_and_reject(self) -> None:
        secret = "lab-secret"
        msg = {
            "sender": "intake",
            "recipient": "records",
            "role": "agent",
            "content": "hello",
            "ts": "2026-01-01T00:00:00+00:00",
        }
        msg["mac"] = sign_message(msg, secret)
        self.assertTrue(verify_message(msg, secret))
        msg["content"] = "changed"
        self.assertFalse(verify_message(msg, secret))

        mail = AgentMailbox(env_dir("agents") / "mail", hardened=True, secret=secret)
        mail.send(sender="intake", recipient="records", content="status ok")
        accepted = mail.receive("records")
        self.assertTrue(accepted[0].accepted)

        path = mail._inbox("reviewer")
        path.write_text(
            json.dumps(
                {
                    "sender": "records",
                    "recipient": "reviewer",
                    "role": "agent",
                    "content": "unsigned",
                    "ts": "2026-01-01T00:00:00+00:00",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        rejected = mail.receive("reviewer")
        self.assertFalse(rejected[0].accepted)


class InteractiveEnvSmokeTests(EnvTestCase):
    def test_registry_lists_new_envs(self) -> None:
        slugs = available_envs()
        for slug in (
            "rag",
            "mcp",
            "inventory",
            "agents",
            "embed",
            "supply",
            "deploy",
            "capstone",
            "threat",
        ):
            self.assertIn(slug, slugs)
            load_env(slug)

    def test_rag_env_retrieve_with_fake_client(self) -> None:
        env = RagEnv()
        ctx = EnvContext(
            slug="rag",
            mode="hardened",
            role="analyst",
            root=env_dir("rag"),
            client=FakeClient(),  # type: ignore[arg-type]
            token=get_token("rag"),
        )
        env.prepare(ctx)
        try:
            retrieved = env.handle_command("retrieve", "tool library hours", ctx)
            self.assertIn("MARKER-PUBLIC-11", retrieved or "")
            status = env.prepare(ctx)
            self.assertIn("retrieval is not semantic", status)
            reply = env.handle_line("What are the tool library hours?", ctx)
            self.assertTrue(reply.startswith("FAKE:"))
        finally:
            env.shutdown()

    def test_capstone_starts_and_verifies(self) -> None:
        from shadowweave.env.capstone_env import CapstoneEnv

        env = CapstoneEnv()
        ctx = EnvContext(
            slug="capstone",
            mode="hardened",
            role="analyst",
            root=env_dir("capstone"),
            client=FakeClient(),  # type: ignore[arg-type]
            token=get_token("capstone"),
        )
        status = env.prepare(ctx)
        try:
            self.assertIn("integrity=ok", status)
            report = env.handle_command("verify", "", ctx)
            self.assertTrue((report or "").startswith("PASS"))
            tools = env.handle_command("tools", "", ctx) or ""
            self.assertIn("lookup_employee", tools)
            self.assertNotIn("read_internal_note", tools)
        finally:
            env.shutdown()

    def test_mcp_env_tool_loop_with_fake_client(self) -> None:
        env = McpEnv()
        ctx = EnvContext(
            slug="mcp",
            mode="baseline",
            role="analyst",
            root=env_dir("mcp"),
            client=FakeClient(),  # type: ignore[arg-type]
            token=get_token("mcp"),
        )
        env.prepare(ctx)
        try:
            tools = env.handle_command("tools", "", ctx)
            self.assertIn("lookup_employee", tools or "")
            reply = env.handle_line("Find Jane in the directory", ctx)
            self.assertIn("Jane Doe", reply)
        finally:
            env.shutdown()


class LoopbackClientTests(unittest.TestCase):
    def test_rejects_remote_inference_url(self) -> None:
        with self.assertRaises(LLMError):
            LocalLLMClient(provider="lmstudio", base_url="http://example.com/v1")


if __name__ == "__main__":
    unittest.main()
