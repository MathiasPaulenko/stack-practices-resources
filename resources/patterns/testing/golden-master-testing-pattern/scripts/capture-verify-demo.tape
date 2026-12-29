Output "outputs/golden-master-capture-verify.mp4"

Set Shell "bash"
Set FontSize 18
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 18ms

Hide
Type "export PS1='golden-master$ '" Enter
Type "cd .visual-work && clear" Enter
Show

Type "python golden_master.py capture inputs.txt baseline.tsv -- python original.py" Enter
Sleep 1800ms
Type "python golden_master.py verify inputs.txt baseline.tsv -- python original.py" Enter
Sleep 1900ms
Type "python golden_master.py verify inputs.txt baseline.tsv -- python mutant.py" Enter
Sleep 2600ms
Type "echo verify_exit=$?" Enter
Sleep 1700ms
Screenshot "outputs/golden-master-capture-verify.png"
