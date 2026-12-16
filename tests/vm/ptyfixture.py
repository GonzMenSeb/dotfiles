import shlex

from tests.vm import vm

ROOT = "/tmp/ichor-pty"
IDENTITY = "git -c user.name=ichor -c user.email=ichor@example.invalid"
KUBECONFIG = """apiVersion: v1
kind: Config
current-context: staging
contexts:
- name: staging
  context:
    cluster: staging
    user: ichor
    namespace: proxies
- name: prod-co
  context:
    cluster: prod-co
    user: ichor
    namespace: proxies
"""


class Fixture:
    def __init__(self, root=ROOT):
        self.root = root
        self.home = f"{root}/home"
        self.k8s = f"{self.home}/work/platform/k8s"
        self.edge = f"{self.home}/work/platform/terraform/edge"
        self.dotfiles = f"{self.home}/dotfiles"
        self.kubeconfig = f"{self.home}/.kube/config"

    def script(self):
        root, home = shlex.quote(self.root), shlex.quote(self.home)
        return f"""set -e
rm -rf {root}
mkdir -p {home}/.kube {root}/remotes
export GIT_AUTHOR_NAME=ichor GIT_AUTHOR_EMAIL=ichor@example.invalid GIT_COMMITTER_NAME=ichor GIT_COMMITTER_EMAIL=ichor@example.invalid
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
repo() {{
  git init -q -b main "$1"
  git init -q --bare -b main {root}/remotes/"$(basename "$1")".git
  git -C "$1" remote add origin {root}/remotes/"$(basename "$1")".git
}}
publish() {{
  git -C "$1" add -A
  git -C "$1" commit -qm initial
  git -C "$1" push -qu origin main
}}
repo {shlex.quote(self.k8s)}
echo 'kind: Deployment' > {shlex.quote(self.k8s)}/deploy.yaml
publish {shlex.quote(self.k8s)}
repo {shlex.quote(self.edge)}
echo 'terraform {{}}' > {shlex.quote(self.edge)}/main.tf
mkdir {shlex.quote(self.edge)}/.terraform
echo staging > {shlex.quote(self.edge)}/.terraform/environment
echo .terraform >> {shlex.quote(self.edge)}/.git/info/exclude
publish {shlex.quote(self.edge)}
repo {shlex.quote(self.dotfiles)}
echo 'zsh' > {shlex.quote(self.dotfiles)}/zshrc
echo 'git' > {shlex.quote(self.dotfiles)}/gitconfig
publish {shlex.quote(self.dotfiles)}
echo changed >> {shlex.quote(self.dotfiles)}/zshrc
echo changed >> {shlex.quote(self.dotfiles)}/gitconfig
echo notes > {shlex.quote(self.dotfiles)}/notes.txt
cat > {shlex.quote(self.kubeconfig)} <<'KUBECONFIG'
{KUBECONFIG}KUBECONFIG
ln -s "$HOME/.config" {home}/.config
"""

    def build(self):
        vm.ssh(self.script())

    def ahead(self, repo):
        return f"{IDENTITY} -C {repo} commit -q --allow-empty -m ahead"

    def dirty(self, repo, name):
        return f"echo changed >> {repo}/{name}"

    def commit_all(self, repo):
        return f"git -C {repo} add -A && {IDENTITY} -C {repo} commit -qm all"

    def use_context(self, name):
        return f"sed -i 's/^current-context: .*/current-context: {name}/' {self.kubeconfig}"
