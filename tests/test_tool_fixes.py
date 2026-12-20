"""Offline regression tests for the Kanboard API parameter fixes.

These verify that every tool sends named parameters matching the Kanboard
JSON-RPC procedure signatures (the underlying kanboard client silently drops
positional arguments, which previously made every parameterized tool fail
with "Invalid params").
"""

import inspect

from kanboard_mcp.client import KanboardClient
from kanboard_mcp.tools import (
    boards,
    categories,
    columns,
    comments,
    files,
    links,
    projects,
    subtasks,
    tags,
    tasks,
    users,
)


class FakeMCP:
    """Captures tool functions registered via the @mcp.tool() decorator."""

    def __init__(self):
        self.tools = {}

    def tool(self):
        def deco(fn):
            self.tools[fn.__name__] = fn
            return fn

        return deco


class FakeClient:
    """Records call_api invocations and returns canned responses."""

    def __init__(self, responses):
        self.responses = dict(responses)
        self.calls = []

    def call_api(self, method_name, **kwargs):
        self.calls.append((method_name, kwargs))
        value = self.responses[method_name]
        if callable(value):
            return value(kwargs)
        return value


def _register(module, client):
    mcp = FakeMCP()
    module.register_tools(mcp, client)
    return mcp.tools


def test_get_all_tasks_merges_open_and_closed():
    client = FakeClient({"get_all_tasks": lambda kw: [10, 11] if kw["status_id"] == 1 else [20]})
    tools = _register(tasks, client)
    result = tools["getAllTasks"](project_id=1)
    assert result["success"] is True
    assert result["data"] == [10, 11, 20]
    assert result["count"] == 3
    assert client.calls == [
        ("get_all_tasks", {"project_id": 1, "status_id": 1}),
        ("get_all_tasks", {"project_id": 1, "status_id": 0}),
    ]


def test_get_all_tasks_with_explicit_status():
    client = FakeClient({"get_all_tasks": lambda kw: [10]})
    tools = _register(tasks, client)
    result = tools["getAllTasks"](project_id=1, status_id=0)
    assert result["success"] is True
    assert result["data"] == [10]
    assert client.calls == [("get_all_tasks", {"project_id": 1, "status_id": 0})]


def test_search_tasks_sends_only_supported_params():
    client = FakeClient({"search_tasks": []})
    tools = _register(tasks, client)
    result = tools["searchTasks"](project_id=2, query="category:backend")
    assert result["success"] is True
    assert client.calls == [("search_tasks", {"project_id": 2, "query": "category:backend"})]


def test_update_subtask_resolves_parent_task_id():
    client = FakeClient({"get_subtask": {"id": 5, "task_id": 9}, "update_subtask": True})
    tools = _register(subtasks, client)
    result = tools["updateSubtask"](subtask_id=5, title="new")
    assert result["success"] is True
    assert ("update_subtask", {"id": 5, "task_id": 9, "title": "new"}) in client.calls


def test_update_subtask_missing_subtask():
    client = FakeClient({"get_subtask": None})
    tools = _register(subtasks, client)
    result = tools["updateSubtask"](subtask_id=404)
    assert result["success"] is False


def test_set_task_tags_resolves_project_id():
    client = FakeClient({"get_task": {"id": 7, "project_id": 3}, "set_task_tags": True})
    tools = _register(tags, client)
    result = tools["setTaskTags"](task_id=7, tags=["bug"])
    assert result["success"] is True
    assert ("set_task_tags", {"project_id": 3, "task_id": 7, "tags": ["bug"]}) in client.calls


def test_set_task_tags_explicit_project_id():
    client = FakeClient({"set_task_tags": True})
    tools = _register(tags, client)
    result = tools["setTaskTags"](task_id=7, tags=["bug"], project_id=4)
    assert result["success"] is True
    assert ("set_task_tags", {"project_id": 4, "task_id": 7, "tags": ["bug"]}) in client.calls


def test_create_task_file_resolves_project_id():
    client = FakeClient({"get_task": {"id": 7, "project_id": 3}, "create_task_file": 12})
    tools = _register(files, client)
    result = tools["createTaskFile"](task_id=7, filename="a.txt", blob="Zm9v")
    assert result["success"] is True
    assert ("create_task_file", {"project_id": 3, "task_id": 7, "filename": "a.txt", "blob": "Zm9v"}) in client.calls


def test_create_comment_defaults_user_id():
    client = FakeClient({"get_me": {"id": 42}, "create_comment": 5})
    tools = _register(comments, client)
    result = tools["createComment"](task_id=1, content="hello")
    assert result["success"] is True
    assert ("create_comment", {"task_id": 1, "user_id": 42, "content": "hello"}) in client.calls


def test_update_comment_uses_id_param():
    client = FakeClient({"update_comment": True})
    tools = _register(comments, client)
    result = tools["updateComment"](comment_id=8, content="edited")
    assert result["success"] is True
    assert ("update_comment", {"id": 8, "content": "edited"}) in client.calls


def test_update_link_signature():
    client = FakeClient({"update_link": True})
    tools = _register(links, client)
    result = tools["updateLink"](link_id=1, opposite_link_id=2, label="relates")
    assert result["success"] is True
    assert ("update_link", {"link_id": 1, "opposite_link_id": 2, "label": "relates"}) in client.calls


def test_get_project_by_name_param():
    client = FakeClient({"get_project_by_name": {"id": 1}})
    tools = _register(projects, client)
    result = tools["getProjectByName"](project_name="devops")
    assert result["success"] is True
    assert ("get_project_by_name", {"name": "devops"}) in client.calls


def test_get_project_activities_sends_list():
    client = FakeClient({"get_project_activities": []})
    tools = _register(projects, client)
    result = tools["getProjectActivities"](project_id=3)
    assert result["success"] is True
    assert ("get_project_activities", {"project_ids": [3]}) in client.calls


def test_read_tools_send_named_params():
    client = FakeClient({
        "get_all_projects": [],
        "get_project_by_id": {"id": 1},
        "get_project_activity": [],
        "get_category": {"id": 1},
        "get_all_categories": [],
        "get_columns": [],
        "get_column": {"id": 1},
        "get_board": [],
        "get_user": {"id": 1},
        "get_user_by_name": {"id": 1},
        "get_all_users": [],
        "get_me": {"id": 1},
        "get_my_dashboard": {},
        "get_my_activity_stream": [],
        "get_my_projects_list": [],
        "get_my_overdue_tasks": [],
        "get_my_projects": [],
        "get_all_tags": [],
        "get_tags_by_project": [],
        "get_task_tags": {},
        "get_task": {"id": 7, "project_id": 3},
        "get_task_by_reference": {"id": 7},
        "get_overdue_tasks": [],
        "get_overdue_tasks_by_project": [],
        "get_all_task_links": [],
        "get_task_link_by_id": {"id": 1},
        "get_opposite_link_id": 2,
        "get_link_by_label": {"id": 1},
        "get_link_by_id": {"id": 1},
        "get_all_links": [],
        "get_all_comments": [],
        "get_comment": {"id": 1},
        "get_all_subtasks": [],
        "get_subtask": {"id": 5},
        "get_all_task_files": [],
        "get_task_file": {"id": 1},
        "download_task_file": "content",
    })
    tools = {}
    for module in (projects, categories, columns, boards, comments, users,
                   links, subtasks, tags, tasks, files):
        tools.update(_register(module, client))

    calls = [
        (tools["getAllProjects"], {}),
        (tools["getProjectById"], {"project_id": 1}),
        (tools["getProjectActivity"], {"project_id": 1}),
        (tools["getCategory"], {"category_id": 1}),
        (tools["getAllCategories"], {"project_id": 1}),
        (tools["getColumns"], {"project_id": 1}),
        (tools["getColumn"], {"column_id": 1}),
        (tools["getBoard"], {"project_id": 1}),
        (tools["getUser"], {"user_id": 1}),
        (tools["getUserByName"], {"username": "admin"}),
        (tools["getAllUsers"], {}),
        (tools["getMe"], {}),
        (tools["getMyDashboard"], {}),
        (tools["getMyActivityStream"], {}),
        (tools["getMyProjectsList"], {}),
        (tools["getMyOverdueTasks"], {}),
        (tools["getMyProjects"], {}),
        (tools["getAllTags"], {}),
        (tools["getTagsByProject"], {"project_id": 1}),
        (tools["getTaskTags"], {"task_id": 7}),
        (tools["getTask"], {"task_id": 7}),
        (tools["getTaskByReference"], {"project_id": 3, "reference": "DEGAT-1"}),
        (tools["getOverdueTasks"], {}),
        (tools["getOverdueTasksByProject"], {"project_id": 1}),
        (tools["getAllTaskLinks"], {"task_id": 7}),
        (tools["getTaskLinkById"], {"task_link_id": 1}),
        (tools["getOppositeLinkId"], {"link_id": 1}),
        (tools["getLinkByLabel"], {"label": "relates to"}),
        (tools["getLinkById"], {"link_id": 1}),
        (tools["getAllLinks"], {}),
        (tools["getAllComments"], {"task_id": 7}),
        (tools["getComment"], {"comment_id": 1}),
        (tools["getAllSubtasks"], {"task_id": 7}),
        (tools["getSubtask"], {"subtask_id": 5}),
        (tools["getAllTaskFiles"], {"task_id": 7}),
        (tools["getTaskFile"], {"file_id": 1}),
        (tools["downloadTaskFile"], {"file_id": 1}),
    ]
    for fn, kwargs in calls:
        result = fn(**kwargs)
        assert result.get("success") is True, f"{fn.__name__} failed: {result}"


def test_call_api_is_keyword_only():
    params = inspect.signature(KanboardClient.call_api).parameters
    assert "args" not in params
    assert any(p.kind == p.VAR_KEYWORD for p in params.values())