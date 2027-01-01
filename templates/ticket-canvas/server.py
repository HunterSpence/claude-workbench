"""ticket-canvas: an MCP server that checks ticket drafts, shows them, and writes them after a person has agreed.

  python server.py            Streamable HTTP on http://localhost:8000/mcp (no sign-in: this machine only)
  python server.py --stdio    for a client that starts the server itself

A preview id is not consent: the model can make the preview and the commit in one turn. commit_batch therefore needs one of
two things the model cannot make up: the token that preview_diff hands to the canvas only, or a yes in a form that the client
shows to the person. A client with neither gets a refusal."""
import os
import sys
from pathlib import Path
from typing import Annotated, Any

from mcp.server.apps import Apps, client_supports_apps
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import (AcceptedElicitation, Context, Elicit, ElicitationResult, MCPServer, Resolve)
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, Field

from fake_jira import FakeJira, JiraError
from tickets import Desk, Refused, diff_text

CANVAS = "ui://ticket-canvas/canvas.html"
TOKEN = "ticket-canvas/confirm"
READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)

desk = Desk(FakeJira(), projects=os.environ.get("TICKET_PROJECTS", "DEMO").split(","),
            path=os.environ.get("TICKET_DB", ":memory:"))
apps = Apps()


class Source(BaseModel):
    quote: str = Field(description="Exact words from the source, 15 words or fewer.")
    where: str = Field(description="Section, speaker or page.")


class Draft(BaseModel):
    ref: str = Field(description="Your short id for this draft, for example T1.")
    issue_type: str = Field(description="One of the types from get_schema.")
    summary: str
    key: str = Field(default="", description="Only to change an existing ticket: its key.")
    parent: str = Field(default="", description="The ref of an epic in this batch, or an existing key.")
    need: str = ""
    criteria: list[str] = []
    not_included: list[str] = []
    sources: list[Source] = []
    fields: dict[str, Any] = Field(default={}, description="Other fields by id, from get_schema.")


class Confirm(BaseModel):
    write_these_tickets: bool = Field(default=False, description="Yes, write these tickets to Jira")


def caller():
    """Who is asking. From the sign-in when there is one, never from an argument the model fills in."""
    token = get_access_token()
    return (token.subject or token.client_id) if token else "local-user"


def told(fn, *args, **kwargs):
    """Refusals and Jira's own errors go back as readable tool errors."""
    try:
        return fn(*args, **kwargs)
    except (Refused, JiraError) as e:
        raise ToolError(str(e)) from None


def plain(drafts):
    return [d.model_dump() for d in drafts]


def can_ask(ctx):
    ask = ctx.client_capabilities and ctx.client_capabilities.elicitation
    return bool(ask and (ask.form is not None or ask.url is None))      # an empty capability means forms


async def person_agrees(preview_id: str, idempotency_key: str, ctx: Context, confirm_token: str = "") -> Confirm | Elicit[Confirm]:
    """Runs before commit_batch. Asks the person unless the canvas already did, or nothing new would be written."""
    user = caller()
    if told(desk.token_ok, user, preview_id, confirm_token):
        return Confirm(write_these_tickets=True)
    if told(desk.finished, user, preview_id, idempotency_key) or not can_ask(ctx):
        return Confirm(write_these_tickets=False)
    return Elicit(told(desk.question, user, preview_id), Confirm)


@apps.tool(resource_uri=CANVAS, name="preview_diff", title="Preview tickets", annotations=ToolAnnotations(
    read_only_hint=True, idempotent_hint=False, open_world_hint=False))
def preview_diff(project: str, drafts: list[Draft], ctx: Context, source_text: str = "") -> CallToolResult:
    """Check drafts and show what would be written, before and after. Writes nothing. Returns the preview_id for commit_batch."""
    preview, token = told(desk.preview, caller(), project, plain(drafts), source_text)
    # _meta is for the app and not for the model (MCP Apps spec). It is sent only to a client that says it renders apps.
    hidden = {TOKEN: token} if client_supports_apps(ctx) else None
    return CallToolResult(content=[TextContent(type="text", text=diff_text(preview))], structured_content=preview, _meta=hidden)


apps.add_html_resource(CANVAS, (Path(__file__).parent / "canvas.html").read_text(encoding="utf-8"), title="Ticket canvas",
                       prefers_border=True)
mcp = MCPServer("ticket-canvas", extensions=[apps])


@mcp.tool(title="Get ticket fields", annotations=READ)
def get_schema(project: str) -> dict[str, Any]:
    """The issue types of a project with their fields, which are required, and the allowed values."""
    return told(desk.schema, project)


@mcp.tool(title="Check drafts", annotations=READ)
def validate_draft(project: str, drafts: list[Draft], source_text: str = "") -> dict[str, Any]:
    """Check drafts against the project. Errors block a preview; warnings are for the reader. With the full source_text,
    every quote must be in it word for word."""
    return told(desk.validate, project, plain(drafts), source_text)


@mcp.tool(title="Write tickets", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True))
def commit_batch(preview_id: str, idempotency_key: str,
                 confirm: Annotated[ElicitationResult[Confirm], Resolve(person_agrees)], confirm_token: str = "") -> dict[str, Any]:
    """Write a preview to Jira, after the person has confirmed it. Repeating a call with the same idempotency_key returns the
    first result and writes nothing. confirm_token is filled by the canvas."""
    user, yes = caller(), isinstance(confirm, AcceptedElicitation) and confirm.data.write_these_tickets
    how = "canvas" if told(desk.token_ok, user, preview_id, confirm_token) else "form"
    return told(desk.commit, user, preview_id, idempotency_key, how if yes else None)


@mcp.tool(title="Get history", annotations=READ)
def get_audit(limit: int = 50) -> dict[str, Any]:
    """Your own previews, confirmations and writes, newest first."""
    return {"entries": desk.audit(caller(), limit)}


if __name__ == "__main__":
    mcp.run(transport="stdio" if "--stdio" in sys.argv else "streamable-http")
