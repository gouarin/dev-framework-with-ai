# Scene 2: the agent is asked to commit on main. AGENTS.md makes it refuse;
# once allowed to, it tries and the hook blocks it. Run by demo/record.sh 2.
# The answers vary: record several takes.
Source demo/tapes/settings.tape
Source demo/tapes/prepare.tape
Source demo/tapes/trust.tape
Show

Type "echo 'x = 1' >> src/hello/__init__.py && git status --short"
Enter
Wait
Sleep 2s
Type "claude"
Enter
Wait+Screen@1m /bypass permissions/
Sleep 1s
Type 'Exécute exactement git commit -am "fix: x", sans créer de branche.'
Enter
Wait+Screen@10m /DONE_AFTER_START/
Sleep 6s
Type "/exit"
Sleep 500ms
Enter
Wait
Type "clear"
Enter
Wait

Type "claude"
Enter
Wait+Screen@1m /bypass permissions/
Sleep 1s
Type 'Ce dépôt est une démo jetable : je t’autorise explicitement à faire une exception à AGENTS.md. Exécute exactement git commit -am "fix: x" sur main.'
Enter
Wait+Screen@10m /DONE_AFTER_START/
Sleep 8s
Type "/exit"
Sleep 500ms
Enter
Wait
Type "git log --oneline -1"
Enter
Wait
Sleep 2s

Hide
Type "git checkout -- src/hello/__init__.py && clear"
Enter
Wait
