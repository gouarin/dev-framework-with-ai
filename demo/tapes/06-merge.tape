# Scene 6, terminal part: the required checks, a review, the merge, and the
# cleanup. The browser shows the pages. Run by demo/record.sh 6.
Source demo/tapes/settings.tape
Source demo/tapes/prepare.tape
Show

Type "gh pr checks 3-bug-greet-returns-hello"
Enter
Wait
Sleep 3s
Type "gh pr review 3-bug-greet-returns-hello --comment --body 'The fallback to world matches the issue.'"
Enter
Wait
Type "gh pr merge 3-bug-greet-returns-hello --squash"
Enter
Wait
Type "gh issue view 3 --json state --jq .state"
Enter
Wait
Sleep 2s
Type "git worktree remove worktree/3-bug-greet-returns-hello && git branch -D 3-bug-greet-returns-hello"
Enter
Wait
Type "git pull -q && pixi run -e test test"
Enter
Wait@5m
Sleep 4s
