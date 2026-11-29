import os
import json
import argparse
import requests
import yaml

BASE_URL = os.getenv(
    "PAPERCLIP_BASE_URL",
    "http://localhost:3100"
).rstrip("/")

TOKEN = os.getenv("PAPERCLIP_TOKEN")
COMPANY_ID = os.getenv("PAPERCLIP_COMPANY_ID")

PAPERCLIP_ROLE_MAP = {
    "analyst": "researcher",
}


def validate(data):
    agents = data["agents"]
    ids = {a["id"] for a in agents}

    if len(ids) != len(agents):
        raise ValueError("Duplicate agent IDs found")

    for agent in agents:
        parent = agent.get("reports_to")

        if parent and parent not in ids:
            raise ValueError(
                f"Unknown manager {parent} for {agent['id']}"
            )


def ordered_agents(agents):
    remaining = {a["id"]: a for a in agents}
    result = []
    completed = set()

    while remaining:
        ready = [
            a for a in remaining.values()
            if not a.get("reports_to")
            or a["reports_to"] in completed
        ]

        if not ready:
            raise ValueError(
                "Circular or unresolved manager hierarchy"
            )

        for agent in ready:
            result.append(agent)
            completed.add(agent["id"])
            del remaining[agent["id"]]

    return result


def pause_agent(agent_id, headers, template_id):
    response = requests.post(
        f"{BASE_URL}/api/agents/{agent_id}/pause",
        params={"companyId": COMPANY_ID},
        headers=headers,
        json={},
        timeout=30
    )
    response.raise_for_status()

    result = response.json()
    paused_agent = (
        result.get("agent", result)
        if isinstance(result, dict)
        else {}
    )
    if paused_agent.get("status") != "paused":
        raise RuntimeError(
            f"Paperclip did not confirm that {template_id} is paused"
        )


def main(config_path, apply, opencode_model=None):
    if apply and not COMPANY_ID:
        raise ValueError("PAPERCLIP_COMPANY_ID is required when --apply is used")

    if apply and not TOKEN:
        raise ValueError("PAPERCLIP_TOKEN is required")

    with open(config_path, encoding="utf-8") as file:
        config = yaml.safe_load(file)

    agents = config["agents"]
    validate(config)
    if any(a["adapter_type"] == "opencode_local" and not a.get("model") for a in agents) and not opencode_model:
        raise ValueError(
            "OpenCode agents require an explicit provider/model value; "
            "set PAPERCLIP_OPENCODE_MODEL or pass --model"
        )
    agents = ordered_agents(agents)

    headers = {
        "Authorization": f"Bearer {TOKEN or 'DRY-RUN'}",
        "Content-Type": "application/json"
    }

    existing_by_template = {}

    if apply:
        response = requests.get(
            f"{BASE_URL}/api/companies/"
            f"{COMPANY_ID}/agents",
            headers=headers,
            timeout=30
        )
        response.raise_for_status()

        result = response.json()
        roster = (
            result if isinstance(result, list)
            else result.get("agents", [])
        )

        existing_by_template = {
            a["metadata"]["templateId"]: a
            for a in roster
            if isinstance(a.get("metadata"), dict)
            and a["metadata"].get("templateId")
        }

    created = {}

    for agent in agents:
        parent_key = agent.get("reports_to")

        parent_id = None
        if parent_key:
            parent_id = created.get(parent_key)
            if not parent_id:
                existing_parent = existing_by_template.get(parent_key)
                parent_id = existing_parent.get("id") if existing_parent else None

        if parent_key and not parent_id:
            raise ValueError(
                f"Manager not found: {parent_key}"
            )

        names = agent["name"]
        name = names["en"]
        adapter_config = dict(agent.get("adapter_config") or {})
        if agent["adapter_type"] == "opencode_local":
            model = agent.get("model") or opencode_model
            if not model:
                raise ValueError(
                    "OpenCode agents require an explicit provider/model value; "
                    "set PAPERCLIP_OPENCODE_MODEL or pass --model"
                )
            adapter_config["model"] = model
            adapter_config.setdefault("dangerouslySkipPermissions", False)

        payload = {
            "name": name,
            "role": PAPERCLIP_ROLE_MAP.get(agent["role"], agent["role"]),
            "title": agent["title"],
            "reportsTo": parent_id,
            "adapterConfig": adapter_config,
            "capabilities": "\n".join(
                agent.get("capabilities", [])
            ),
            "adapterType": agent["adapter_type"],
            "runtimeConfig": {
                "heartbeat": {
                    "enabled": False
                }
            },
            "instructionsBundle": {
                "entryFile": "AGENTS.md",
                "files": {
                    "AGENTS.md": (
                        agent["instructions"]["en"]
                        + "\n\n"
                        + agent["instructions"]["ar"]
                    )
                }
            },
            "metadata": {
                "templateId": agent["id"],
                "languageSupport": ["ar", "en"]
            }
        }

        print("\nAGENT:", agent["id"])
        print(json.dumps(
            payload,
            ensure_ascii=False,
            indent=2
        ))

        if not apply:
            created[agent["id"]] = agent["id"]
            continue

        if agent["id"] in existing_by_template:
            existing_agent = existing_by_template[agent["id"]]
            existing_id = existing_agent["id"]
            if existing_agent.get("status") != "paused":
                print("PAUSING:", agent["id"])
                pause_agent(existing_id, headers, agent["id"])
                print("PAUSED:", agent["id"])
            else:
                print("SKIP: Agent already exists and is paused")
            created[agent["id"]] = existing_id
            continue

        response = requests.post(
            f"{BASE_URL}/api/companies/"
            f"{COMPANY_ID}/agents",
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()

        result = response.json()
        created_agent = (
            result.get("agent", result)
            if isinstance(result, dict)
            else {}
        )
        agent_id = created_agent.get("id")
        if not agent_id:
            raise RuntimeError(
                "Paperclip created the agent but did not return its ID"
            )

        created[agent["id"]] = agent_id

        print("CREATED:", agent["id"])
        pause_agent(agent_id, headers, agent["id"])
        print("PAUSED:", agent["id"])

    print("\nBootstrap completed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--config",
        default="agents/company-a.yaml"
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually create agents"
    )

    parser.add_argument(
        "--model",
        default=os.getenv("PAPERCLIP_OPENCODE_MODEL"),
        help="OpenCode model in provider/model format"
    )

    args = parser.parse_args()

    main(args.config, args.apply, args.model)
