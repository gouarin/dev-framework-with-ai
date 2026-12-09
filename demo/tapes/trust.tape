# Hidden: accept Claude Code's trust dialog for the project folder once, so
# that the scenes show the agent and not the dialog.
Hide
Type "claude"
Enter
Wait+Screen@1m /Enter to confirm|bypass permissions/
Sleep 1s
Down
Sleep 500ms
Enter
Wait+Screen@1m /bypass permissions/
Sleep 1s
Type "/exit"
Sleep 500ms
Enter
Wait
Type "clear"
Enter
Wait
