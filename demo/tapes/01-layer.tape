# Scene 1: the framework of the course, then the agent layer through a pull
# request. Run by demo/record.sh 1.
Source demo/tapes/settings.tape
Source demo/tapes/prepare.tape
Show

Type "tree -a -L 2 -I '.git|.pixi'"
Enter
Wait
Sleep 3s
Type "pixi task list"
Enter
Wait
Sleep 2s
Type "clear"
Enter
Wait

Type "git switch -c chore/agent-layer"
Enter
Wait
Type "pixi exec --spec copier copier copy --defaults -d project_name=demo-agent-layer -d 'agents=[claude, copilot]' gh:gouarin/dev-framework-with-ai ."
Enter
Wait@5m
Sleep 2s

# The two snippets, pasted as the readme of the template says.
Hide
Type `python3 "$DEMO_TEMPLATE/demo/paste-snippets.py" && clear`
Enter
Wait
Show
Type "git diff --stat"
Enter
Wait
Sleep 2s
Type "pixi run -e lint pre-commit install"
Enter
Wait@5m
Type "pixi run doctor"
Enter
Wait@5m
Sleep 4s
Type "clear"
Enter
Wait

Type "git add -A && git commit -q -m 'chore: add the agent layer'"
Enter
Wait@5m
Type "pixi run push"
Enter
Wait@5m
Type "gh pr create --title 'chore: add the agent layer' --body 'Adds the agent layer of dev-framework-with-ai.'"
Enter
Wait
Sleep 20s
Type "gh pr checks --watch"
Enter
Wait@15m
Sleep 2s
Type "gh pr merge --squash"
Enter
Wait
Type "git switch main && git pull -q && git log --oneline -2"
Enter
Wait
Sleep 3s
