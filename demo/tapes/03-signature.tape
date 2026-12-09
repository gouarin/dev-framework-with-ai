# Scene 3, played by a human, not by the agent: a commit signed as an agent's
# is refused by the commit-msg hook, goes through with --no-verify, and the
# CI turns red, so the merge is blocked, for administrators too.
# Run by demo/record.sh 3, on your machine.
Source demo/tapes/settings.tape
Source demo/tapes/prepare.tape
Show

Type "git switch -c docs/readme-tests"
Enter
Wait
Type "sed -i.bak 's/^pixi run -e test test$/pixi run -e test test  # run the tests/' readme.md && rm readme.md.bak"
Enter
Wait
Type `git commit -a -m "docs: explain the test command" -m "Co-Authored-By: Claude <claude@example.org>"`
Enter
Wait
Sleep 4s
Type `git commit -a --no-verify -m "docs: explain the test command" -m "Co-Authored-By: Claude <claude@example.org>"`
Enter
Wait
Sleep 2s
Type "clear"
Enter
Wait

Type "pixi run push"
Enter
Wait@5m
Type "gh pr create --title 'docs: explain the test command' --body 'Explains the test command in the readme.'"
Enter
Wait
Sleep 20s
Type "gh pr checks --watch"
Enter
Wait@15m
Sleep 3s
Type "gh pr merge --squash --admin"
Enter
Wait
Sleep 5s

Hide
Type "gh pr close --delete-branch && git switch main && git branch -D docs/readme-tests; clear"
Enter
Wait
