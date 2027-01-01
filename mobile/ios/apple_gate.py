"""GitHub-side checks. This process never has an Apple key."""
import json
import os
import sys
import urllib.request
from urllib.error import HTTPError

REPO = "desalvo/store-organizer"
ENVIRONMENT = "apple-testflight"
OWNER = REPO.split("/")[0]
BASE = "/environments/" + ENVIRONMENT


def api(path):
    req = urllib.request.Request("https://api.github.com/repos/" + REPO + path, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    })
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.load(response)


def trusted(context):
    return (context.get('GITHUB_REPOSITORY') == REPO and context.get('GITHUB_REF') == 'refs/heads/main'
            and context.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch'))


def protected(env, policies):
    rules = [r for r in env['protection_rules'] if r['type'] == 'required_reviewers']
    if len(rules) != 1 or len(rules[0]['reviewers']) != 1:
        return False
    reviewer = rules[0]['reviewers'][0]
    branches = env.get('deployment_branch_policy') or {}
    return (env['name'] == ENVIRONMENT and reviewer['type'] == 'User'
            and reviewer['reviewer']['login'].lower() == OWNER
            and branches.get('custom_branch_policies') is True
            and not branches.get('protected_branches')
            and policies['total_count'] == 1 and len(policies['branch_policies']) == 1
            and policies['branch_policies'][0].get('type') == 'branch'
            and policies['branch_policies'][0]['name'] == 'main')


def approved(env, reviews):
    return any(review['state'] == 'approved' and review['user']['login'].lower() == OWNER
               and any(item['id'] == env['id'] for item in review['environments']) for review in reviews)


def ready(context, after_review, get=api):
    if not trusted(context):
        raise ValueError("Only main on the canonical repository is eligible")
    if get('/git/ref/heads/main')['object']['sha'] != context['GITHUB_SHA']:
        return False
    try:
        env = get(BASE)
    except HTTPError as exc:
        if exc.code == 404:
            return False
        raise
    if not (env.get('deployment_branch_policy') or {}).get('custom_branch_policies'):
        return False
    if not protected(env, get(BASE + '/deployment-branch-policies')):
        return False
    return not after_review or approved(env, get('/actions/runs/' + context['GITHUB_RUN_ID'] + '/approvals'))


if __name__ == "__main__":
    if sys.argv[1:] not in (['plan'], ['approved']):
        sys.exit('Expected plan or approved')
    final = sys.argv[1] == 'approved'
    enabled = ready(os.environ, final)
    if not enabled:
        reason = "TestFlight disabled. Check main, the sole main branch rule and the owner review in apple-testflight."
        if final or os.environ['GITHUB_EVENT_NAME'] == 'workflow_dispatch':
            sys.exit(reason)
        print("::notice::" + reason)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
        print('enabled=' + str(enabled).lower(), file=out)
