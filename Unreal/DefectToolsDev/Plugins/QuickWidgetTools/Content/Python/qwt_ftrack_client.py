"""Read-only Ftrack sign-in and project visibility check for Publish.

Call verify() on a worker thread. There is no Unreal, MCP or ftrack_api
dependency. The HTTP batch follows https://developer.ftrack.com/api/endpoint/
and never creates, updates or publishes anything.
"""

import http.client
import json
import ssl


SITE = "https://defect.ftrackapp.com"
_TIMEOUT = 10
_MAX_RESPONSE = 64 * 1024
_LOGIN = "Ftrack could not verify this account. Check your username and personal API key."
_ACCESS = "Ftrack denied access. Check your account and project permissions."
_PROJECT = "Signed in, but this project was not found. Check Initialize Project and your Ftrack access."
_INVALID = "Ftrack returned an unexpected response. Please try again."


class VerificationError(Exception):
    """A short message safe to display in the Publish panel."""


def _request(username, api_key, project):
    # The only requests are these two bounded queries. User-supplied text
    # cannot contain delimiters or escapes inside the quoted search terms.
    queries = [
        f'select username, is_active from User where username is "{username}" limit 2',
        f'select id, name, full_name from Project where '
        f'(name is "{project}" or full_name is "{project}") limit 2',
    ]
    body = json.dumps([{"action": "query", "expression": q} for q in queries]).encode("utf-8")
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "ftrack-user": username,
        "ftrack-api-key": api_key,
    }
    # Direct HTTPS avoids inherited proxy settings and redirect handlers.
    # Use system roots and hostname verification, without TLS key logging.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = http.client.HTTPSConnection(SITE.removeprefix("https://"), timeout=_TIMEOUT, context=context)
    conn.set_debuglevel(0)
    try:
        conn.request("POST", "/api", body, headers)
        with conn.getresponse() as response:
            if response.status == 401:
                raise VerificationError(_LOGIN)
            if response.status == 403:
                raise VerificationError(_ACCESS)
            if response.status == 429:
                raise VerificationError("Too many Ftrack requests. Wait a minute and try again.")
            if response.status >= 500:
                raise VerificationError("Ftrack is temporarily unavailable. Try again later.")
            if response.status != 200:
                raise VerificationError(_INVALID)
            data = response.read(_MAX_RESPONSE + 1)
            if len(data) > _MAX_RESPONSE:
                raise VerificationError(_INVALID)
            result = json.loads(data.decode("utf-8"))
            if isinstance(result, dict) and "exception" in result:
                # Older Ftrack servers can return application errors with HTTP 200.
                if result["exception"] in ("AuthenticationError", "InvalidCredentialsError"):
                    raise VerificationError(_LOGIN)
                if result["exception"] in ("PermissionError", "PermissionDeniedError"):
                    raise VerificationError(_ACCESS)
                raise VerificationError(_INVALID)
            if response.getheader("FTRACK_ERROR"):
                raise VerificationError(_INVALID)
            return result
    finally:
        conn.close()


def _check(username, api_key, project):
    if not (isinstance(username, str) and username and username.isascii() and username.isprintable()
            and username == username.strip() and len(username) <= 320
            and '"' not in username and '\\' not in username):
        raise VerificationError("Enter your Ftrack username as shown in My Account.")
    if not (isinstance(api_key, str) and api_key and api_key.isascii() and api_key.isprintable()
            and ' ' not in api_key and len(api_key) <= 1024):
        raise VerificationError("Enter your personal Ftrack API key from My Account > Security.")
    if not (isinstance(project, str) and project.strip() and project.isprintable()
            and len(project) <= 512 and '"' not in project and '\\' not in project):
        raise VerificationError("Check your show name in Initialize Project before connecting.")

    result = _request(username, api_key, project)
    if not (isinstance(result, list) and len(result) == 2
            and all(isinstance(r, dict) and "exception" not in r
                    and isinstance(r.get("data"), list) for r in result)):
        raise VerificationError(_INVALID)
    users, projects = (item["data"] for item in result)
    if len(users) != 1 or not isinstance(users[0], dict) or users[0].get("username") != username:
        raise VerificationError(_LOGIN)
    if users[0].get("is_active") is not True:
        if users[0].get("is_active") is False:
            raise VerificationError("This Ftrack account is inactive. Contact your administrator.")
        raise VerificationError(_INVALID)
    if not projects:
        raise VerificationError(_PROJECT)
    if len(projects) != 1:
        raise VerificationError("Multiple Ftrack projects match. Check the show name in Initialize Project.")
    row = projects[0]
    if not isinstance(row, dict) or project not in (row.get("name"), row.get("full_name")):
        raise VerificationError(_INVALID)
    if not all(isinstance(row.get(k), str) and row[k].strip() and row[k].isprintable()
               for k in ("id", "name")):
        raise VerificationError(_INVALID)
    return {"username": username, "project_id": row["id"], "project_name": row["name"]}


def verify(username, api_key, project_name):
    """Check identity and exact short or full project name. Raises VerificationError on failure."""
    try:
        return _check(username, api_key, project_name)
    except VerificationError as exc:
        message = str(exc)
    except TimeoutError:
        message = "Ftrack timed out. Check your connection and try again."
    except ssl.SSLError:
        message = "Could not establish a secure Ftrack connection. Check your network and system clock."
    except (ValueError, RecursionError):
        message = _INVALID
    except Exception:
        message = "Could not reach Ftrack. Check your network and try again."
    # Drop the original traceback, headers, and any untrusted server text.
    del api_key
    raise VerificationError(message)
