# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Upgraded to the `mcp` v2 SDK: `FastMCP` was renamed to `MCPServer` (`mcp.server.mcpserver`). Dependency is now `mcp>=2.0.0,<3`.
- Raised `requires-python` to `>=3.11` (required by the mcp v2 SDK).
- `kanboard` dependency raised to `>=1.1.8`; the client now passes the configured request `timeout` to the library (previously unused, so requests could hang indefinitely).

## [0.1.2] - 2026-12-20

### Fixed
- **All API tools**: parameters are now sent as named arguments matching the Kanboard JSON-RPC procedure signatures. Previously positional arguments were silently dropped by the underlying `kanboard` client, so every tool taking parameters failed with "Invalid params".
- `getAllTasks`: returns both open and closed tasks when `status_id` is omitted (Kanboard's API filters by a single `is_active` value per call).
- `searchTasks`: removed `category_id`/`owner_id`/`due_date`/`status_id` arguments that Kanboard's `searchTasks` does not accept (the server rejects unknown parameters); filtering is done through Kanboard's search syntax in `query`.
- `updateSubtask`: resolves the required parent `task_id` from the existing subtask.
- `setTaskTags`: resolves the required `project_id` (optional explicit argument added).
- `createTaskFile`: resolves the required `project_id` from the task.
- `createComment`: defaults `user_id` to the authenticated user (Kanboard requires it).
- `updateComment`: sends the comment ID under the parameter name `id` expected by Kanboard.
- `updateLink`: corrected arguments to match Kanboard's `updateLink(link_id, opposite_link_id, label)` signature.
- `getProjectByName`: sends the project name under the parameter `name` expected by Kanboard.
- `getProjectActivities`: passes project IDs as the list Kanboard expects.
- `client.py`: removed dead duplicate exception handling; deterministic API errors (bad parameters, unknown methods, auth failures) now fail fast instead of being retried.

### Changed
- `KanboardClient.call_api` is now keyword-only, preventing the silent positional-argument bug from recurring.

## [0.1.0] - 2025-01-17

### Added
- Initial release of Kanboard MCP Server
- Complete implementation of 62+ Kanboard API tools organized by category:
  - Projects (5 tools): getAllProjects, getProjectById, getProjectByName, getProjectActivity, getProjectActivities
  - Tasks (11 tools): getAllTasks, getTask, getTaskByReference, getOverdueTasks, getOverdueTasksByProject, createTask, updateTask, openTask, closeTask, removeTask, searchTasks
  - Categories (2 tools): getCategory, getAllCategories
  - Columns (2 tools): getColumns, getColumn
  - Boards (1 tool): getBoard
  - Comments (5 tools): createComment, getComment, getAllComments, updateComment, removeComment
  - Users (9 tools): getUser, getUserByName, getAllUsers, getMe, getMyDashboard, getMyActivityStream, getMyProjectsList, getMyOverdueTasks, getMyProjects
  - Links (12 tools): createTaskLink, updateTaskLink, getTaskLinkById, getAllTaskLinks, removeTaskLink, getAllLinks, getOppositeLinkId, getLinkByLabel, getLinkById, createLink, updateLink, removeLink
  - Subtasks (5 tools): createSubtask, getSubtask, getAllSubtasks, updateSubtask, removeSubtask
  - Tags (4 tools): getAllTags, getTagsByProject, setTaskTags, getTaskTags
  - Files (6 tools): createTaskFile, getAllTaskFiles, getTaskFile, downloadTaskFile, removeTaskFile, removeAllTaskFiles
- Configuration management with environment variables
- Robust error handling and retry logic
- Comprehensive documentation and examples
- Claude Desktop integration examples
- Entry point script for easy execution

### Features
- Authentication using Kanboard API tokens
- Support for both application and user API authentication
- Configurable SSL verification and connection settings
- Debug mode for detailed logging
- Automatic retry on connection failures
- Type hints and validation throughout codebase

### Documentation
- Complete README with setup instructions
- API reference for all 62+ tools
- Claude Desktop configuration examples
- Troubleshooting guide
- Environment variable configuration guide

[Unreleased]: https://github.com/yourusername/kanboard-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yourusername/kanboard-mcp/releases/tag/v0.1.0