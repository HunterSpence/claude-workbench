"""An in-memory stand-in for Jira Cloud: the few calls the server needs, with Jira's error shape. Replace this file for
real use (README, "Make it real"). Method names match the REST calls they stand for."""

STORY_POINTS = "customfield_10016"      # custom field ids differ per site: always read them from the create metadata


class JiraError(Exception):
    """Jira's 400 answer: {field: message}."""

    def __init__(self, errors):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def _field(name, kind="string", required=False, allowed=None):
    return {"name": name, "type": kind, "required": required, "allowed": allowed}


_BASE = {"summary": _field("Summary", required=True), "description": _field("Description", "adf"),
         "parent": _field("Parent", "issue"), "labels": _field("Labels", "labels")}
TYPES = {
    "Epic": {"level": 1, "fields": _BASE},
    "Story": {"level": 0, "fields": {**_BASE, STORY_POINTS: _field("Story point estimate", "number")}},
    "Bug": {"level": 0, "fields": {**_BASE, "customfield_10050": _field(
        "Severity", "option", required=True, allowed=["Low", "Medium", "High"])}},
}


class FakeJira:
    def __init__(self, project="DEMO"):
        self.project, self.issues, self.n = project, {}, 0
        self.fail_on = set()            # summaries that Jira refuses, for tests

    def create_meta(self, project):
        """GET /rest/api/3/issue/createmeta/{project}/issuetypes, then .../issuetypes/{id} for the fields."""
        if project != self.project:
            raise JiraError({"project": f"project {project} does not exist or you cannot create issues in it"})
        return TYPES

    def get_issue(self, key):
        """GET /rest/api/3/issue/{key}"""
        if key not in self.issues:
            raise JiraError({"issue": f"{key} does not exist or you do not have permission to see it"})
        return self.issues[key]

    def find_by_summary(self, project, summary):
        """POST /rest/api/3/search/jql. Real search can lag behind a create; treat it as a hint."""
        return [k for k, i in self.issues.items()
                if k.startswith(project + "-") and i["fields"]["summary"].casefold() == summary.casefold()]

    def create_issue(self, user, project, issue_type, fields):
        """POST /rest/api/3/issue"""
        self._check(fields)
        self.n += 1
        key = f"{project}-{self.n}"
        self.issues[key] = {"key": key, "type": issue_type, "fields": dict(fields), "version": 1, "by": user}
        return key

    def edit_issue(self, user, key, fields):
        """PUT /rest/api/3/issue/{key}"""
        self._check(fields)
        issue = self.get_issue(key)
        issue["fields"].update(fields)
        issue["version"] += 1           # stands for the "updated" time
        issue["by"] = user

    def _check(self, fields):
        if fields.get("summary") in self.fail_on:
            raise JiraError({"summary": "refused by the fake"})
