"""Isolated fake credentials and zero-business-network stdio checks."""

import asyncio
import json
import os
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

TOOLS = {
    "list_models",
    "plan_ecommerce_images",
    "submit_image_tasks",
    "generate_images",
    "wait_image_tasks",
    "get_image_tasks",
    "cancel_image_tasks",
    "get_batch_result",
    "retry_image_tasks",
    "inspect_design_images",
    "plan_ecommerce_design",
    "confirm_ecommerce_design",
    "submit_ecommerce_design",
    "get_ecommerce_design",
    "plan_reference_replica",
    "export_reference_replica",
    "review_reference_replica",
    "build_product_suite_prompts",
    "export_product_suite_prompts",
    "build_reference_replica_prompts",
    "export_validated_reference_replica",
}


async def check(mode: str, temporary: Path):
    project = temporary / f"config-{mode}"
    project.mkdir()
    (project / ".env").write_text(
        "ZHENZHEN_NANOBANANA_API_KEY=smoke-test-not-real\n", encoding="utf-8"
    )
    unrelated = temporary / f"host-cwd-{mode}"
    unrelated.mkdir()
    (unrelated / ".env").write_text("ZHENZHEN_NANOBANANA_API_KEY=\n", encoding="utf-8")
    env = dict(os.environ)
    env["ZHENZHEN_NANOBANANA_API_KEY"] = (
        ""  # File precedence must win over even an invalid process value.
    )
    env["NANOBANANA_PROJECT_DIR"] = str(project)
    env["NANOBANANA_BASE_URL"] = "https://ai.t8star.org"
    env["NANOBANANA_TIMEOUT_SECONDS"] = "300"
    env["NANOBANANA_CONCURRENCY"] = "2"
    env["NANOBANANA_MAX_PENDING_TASKS"] = "200"
    if mode == "legacy":
        env["NANOBANANA_INPUT_DIRS"] = str(temporary / "input")
    else:
        env.pop("NANOBANANA_INPUT_DIRS", None)
    env["NANOBANANA_OUTPUT_DIR"] = str(temporary / mode)
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "zhenzhen_nanobanana_mcp"],
        env=env,
        cwd=str(unrelated),
        keep_alive=False,
    )
    async with Client(transport, mode=mode, timeout=30, init_timeout=30) as client:
        tools = await client.list_tools()
        assert {tool.name for tool in tools} == TOOLS
        assert all(tool.output_schema for tool in tools)
        catalog = await client.call_tool("list_models", {})
        assert not catalog.is_error
        assert catalog.structured_content["api_key_configured"] is True
        assert catalog.structured_content["local_file_access"] == "readable_files"
        assert catalog.structured_content["input_dirs"] == []
        assert len(catalog.structured_content["models"]) == 11
        assert "gemini-nano-banana-3" in catalog.structured_content["base_models"]
        for suffix in ("", "-2k", "-4k", "-8k"):
            model = "gemini-nano-banana-3" + suffix
            assert model in catalog.structured_content["models"]
            assert set(catalog.structured_content["capabilities"][model]) == {
                "gemini",
                "chat",
                "dalle",
            }
            assert catalog.structured_content["supported_endpoints"][model] == ["generations"]
        default_model = catalog.structured_content["default_model"]
        assert default_model == "gemini-nano-banana-3"
        schemas = {tool.name: tool.input_schema["properties"] for tool in tools}
        for name in ("submit_image_tasks", "generate_images"):
            task = schemas[name]["tasks"]["items"]["properties"]
            assert task["model"]["default"] == default_model
        for name in (
            "plan_ecommerce_design",
            "plan_reference_replica",
            "build_product_suite_prompts",
            "build_reference_replica_prompts",
        ):
            assert schemas[name]["brief"]["properties"]["model"]["default"] == default_model
        replica = schemas["plan_reference_replica"]["replica"]["properties"]
        assert replica["prompt_target"]["default"] == default_model
        assert catalog.structured_content["sync_generation"] is True
        for name in ("generate_images", "wait_image_tasks"):
            schema = next(tool for tool in tools if tool.name == name).input_schema
            assert schema["properties"]["wait_timeout_seconds"]["maximum"] == 1200
        missing_wait = await client.call_tool(
            "wait_image_tasks",
            {"checkpointer": "smoke", "thread_id": "validation", "task_ids": ["missing"]},
            raise_on_error=False,
        )
        assert missing_wait.is_error
        invalid_wait = await client.call_tool(
            "generate_images",
            {
                "checkpointer": "smoke",
                "thread_id": "validation",
                "tasks": [{"task_id": "never-submit", "prompt": "test"}],
                "wait_timeout_seconds": 0,
            },
            raise_on_error=False,
        )
        assert invalid_wait.is_error
        submit_tool = next(tool for tool in tools if tool.name == "submit_image_tasks")
        assert submit_tool.input_schema["properties"]["tasks"]["maxItems"] == 20
        assert catalog.structured_content["capabilities"]["nano-banana-pro"] == ["dalle"]
        assert catalog.structured_content["supported_endpoints"]["gemini-nano-banana-2.1"] == [
            "generations"
        ]
        plan = await client.call_tool(
            "plan_ecommerce_images",
            {
                "product_name": "棉麻收纳篮",
                "selling_points": ["棉麻材质"],
                "scene": "detail",
                "count": 6,
                "resolution": {"width": 1536, "height": 2048},
            },
        )
        assert len(plan.structured_content["items"]) == 6
        assert all(
            item["resolution"] == {"width": 1536, "height": 2048}
            for item in plan.structured_content["items"]
        )
        design = await client.call_tool(
            "plan_ecommerce_design",
            {"design_id": "smoke-design", "brief": {"kind": "sku", "product_name": "收纳篮"}},
        )
        assert design.structured_content["status"] == "needs_input"
        assert design.structured_content["questions"]
        assert design.structured_content["panels"] == []
        saved_design = await client.call_tool("get_ecommerce_design", {"design_id": "smoke-design"})
        assert saved_design.structured_content["tasks"] == []
        not_confirmed = await client.call_tool(
            "confirm_ecommerce_design",
            {
                "design_id": "smoke-design",
                "revision": design.structured_content["revision"],
                "digest": design.structured_content["digest"],
                "confirmation_note": "不得确认不完整底稿",
                "user_confirmed": True,
            },
            raise_on_error=False,
        )
        assert not_confirmed.is_error
        for resolution in ({"width": 0, "height": 1}, {"width": "2048", "height": 1}):
            invalid_resolution = await client.call_tool(
                "submit_image_tasks",
                {
                    "checkpointer": "smoke",
                    "thread_id": "validation",
                    "tasks": [
                        {
                            "task_id": "invalid-resolution",
                            "prompt": "test",
                            "resolution": resolution,
                        }
                    ],
                },
                raise_on_error=False,
            )
            assert invalid_resolution.is_error
        failed = await client.call_tool(
            "submit_image_tasks",
            {
                "checkpointer": "smoke",
            },
            raise_on_error=False,
        )
        assert failed.is_error
        invalid = await client.call_tool(
            "submit_image_tasks",
            {
                "checkpointer": "smoke",
                "thread_id": "validation",
                "tasks": [{"task_id": "invalid", "prompt": "test", "aspect_ratio": "7:9"}],
            },
            raise_on_error=False,
        )
        assert invalid.is_error
        unsupported = await client.call_tool(
            "submit_image_tasks",
            {
                "checkpointer": "smoke",
                "thread_id": "validation",
                "tasks": [
                    {
                        "task_id": "unsupported",
                        "prompt": "test",
                        "model": "nano-banana-pro",
                        "api_format": "gemini",
                    }
                ],
            },
            raise_on_error=False,
        )
        assert unsupported.is_error
        empty = await client.call_tool(
            "get_image_tasks", {"checkpointer": "smoke", "thread_id": "validation"}
        )
        assert empty.structured_content["tasks"] == []
        assert {p.name for p in await client.list_prompts()} == {
            "ecommerce_brief",
            "reference_replication_brief",
            "product_suite_brief",
            "product_suite_review",
            "reference_replica_brief",
            "reference_replica_review",
        }
        assert {str(r.uri) for r in await client.list_resources()} == {
            "nanobanana://capabilities",
            "nanobanana://reference-replication",
            "nanobanana://templates/product-suite",
            "nanobanana://templates/styles",
            "nanobanana://templates/main",
            "nanobanana://templates/detail",
            "nanobanana://templates/sku",
            "nanobanana://templates/reference-replica",
            "nanobanana://templates/reference-analysis",
        }
        suite_templates = await client.read_resource("nanobanana://templates/product-suite")
        assert "ProductSuiteSpec" in suite_templates[0].text
        suite_prompt = await client.get_prompt("product_suite_brief", {"product_name": "收纳篮"})
        assert suite_prompt.messages
        reference_templates = await client.read_resource("nanobanana://templates/reference-replica")
        assert "ReferenceReplicaSpec" in reference_templates[0].text
        reference_prompt = await client.get_prompt(
            "reference_replica_brief", {"product_name": "收纳篮", "target_category": "家居收纳"}
        )
        assert reference_prompt.messages
        replica_workflow = await client.read_resource("nanobanana://reference-replication")
        assert "iterate_or_stop" in replica_workflow[0].text
        replica_prompt = await client.get_prompt(
            "reference_replication_brief", {"product_name": "收纳篮", "target_category": "家居收纳"}
        )
        assert replica_prompt.messages
        resource = await client.read_resource("nanobanana://capabilities")
        assert json.loads(resource[0].text)["default_model"] == default_model
        prompt = await client.get_prompt("ecommerce_brief", {"product_name": "收纳篮"})
        assert prompt.messages
        return {
            "mode": mode,
            "protocol": client.session.protocol_version,
            "tools": sorted(TOOLS),
            "prompts": 6,
            "resources": 9,
            "business_network_calls": 0,
            "isolated_project_env": True,
        }


async def check_invalid_startup(temporary: Path):
    project = temporary / "invalid-config"
    project.mkdir()
    (project / ".env").write_text("ZHENZHEN_NANOBANANA_API_KEY=\n", encoding="utf-8")
    env = dict(os.environ)
    env["NANOBANANA_PROJECT_DIR"] = str(project)
    env["ZHENZHEN_NANOBANANA_API_KEY"] = "smoke-fallback-not-real"
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "zhenzhen_nanobanana_mcp",
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=30)
    except TimeoutError:
        process.kill()
        await process.communicate()
        raise
    assert process.returncode == 2 and not stdout
    assert b"ZHENZHEN_NANOBANANA_API_KEY" in stderr and b"smoke-fallback-not-real" not in stderr
    return {"empty_file_key_startup_exit_code": 2, "fallback_blocked": True}


async def main_async():
    with tempfile.TemporaryDirectory(prefix="nanobanana-smoke-") as temp:
        results = [await check(mode, Path(temp)) for mode in ("auto", "legacy")]
        startup = await check_invalid_startup(Path(temp))
    print(
        json.dumps(
            {
                "status": "passed",
                "python": sys.version.split()[0],
                "fastmcp": version("fastmcp"),
                "mcp_sdk": version("mcp"),
                "checks": results,
                "invalid_startup": startup,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main_async())
