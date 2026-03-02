"""URL builders for Microsoft Graph API endpoints."""

BASE = "https://graph.microsoft.com/v1.0"


def me() -> str:
    return f"{BASE}/me"


def joined_teams() -> str:
    return f"{BASE}/me/joinedTeams"


def team_channels(team_id: str) -> str:
    return f"{BASE}/teams/{team_id}/channels"


def channel_messages(team_id: str, channel_id: str) -> str:
    return f"{BASE}/teams/{team_id}/channels/{channel_id}/messages"


# --- Groups API (alternative path using Group.Read.All scope) ---

def group_threads(group_id: str) -> str:
    """List conversation threads for the group backing a team. (team_id == group_id)"""
    return f"{BASE}/groups/{group_id}/threads"


def group_thread_posts(group_id: str, thread_id: str) -> str:
    """List posts in a conversation thread."""
    return f"{BASE}/groups/{group_id}/threads/{thread_id}/posts"


def group_conversations(group_id: str) -> str:
    """List all conversations for a group."""
    return f"{BASE}/groups/{group_id}/conversations"


def group_conversation_threads(group_id: str, conversation_id: str) -> str:
    """List threads in a specific conversation."""
    return f"{BASE}/groups/{group_id}/conversations/{conversation_id}/threads"


# --- Education API (may 403 without education scopes) ---

def education_classes() -> str:
    return f"{BASE}/education/me/classes"


def education_assignments(class_id: str) -> str:
    return f"{BASE}/education/classes/{class_id}/assignments"


# --- Drive/Files API (uses Files.ReadWrite.All scope) ---

def team_drives(team_id: str) -> str:
    """List all drives (document libraries) for a team."""
    return f"{BASE}/groups/{team_id}/drives"


def drive_root_children(drive_id: str) -> str:
    """List items in the root of a specific drive."""
    return f"{BASE}/drives/{drive_id}/root/children"


def drive_item_children_by_drive(drive_id: str, item_id: str) -> str:
    """List children of a drive item (folder) in a specific drive."""
    return f"{BASE}/drives/{drive_id}/items/{item_id}/children"


def drive_item_content_by_drive(drive_id: str, item_id: str) -> str:
    """Download URL for a drive item."""
    return f"{BASE}/drives/{drive_id}/items/{item_id}/content"
