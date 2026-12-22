# What Git Bash opened by Bottega reads first. It sets the shell up as a login shell would,
# without writing anything in the user's home folder.

# No history file. Set before the user's files too: assigning HISTFILESIZE cuts the file.
export HISTFILE=/dev/null LESSHISTFILE=-

# /etc/profile creates ~/.bash_profile when it finds a ~/.bashrc alone: show it a home with
# neither of them.
bottega_home=$HOME
HOME=/etc
. /etc/profile
HOME=$bottega_home
unset bottega_home
PATH="$HOME/bin:$PATH"

# The user's startup file, as in a login shell; ~/.bashrc if there is none.
if [ -f ~/.bash_profile ]; then . ~/.bash_profile
elif [ -f ~/.bash_login ]; then . ~/.bash_login
elif [ -f ~/.profile ]; then . ~/.profile
elif [ -f ~/.bashrc ]; then . ~/.bashrc
fi
case $- in *i*) if [ -f ~/.config/git/git-prompt.sh ]; then . ~/.config/git/git-prompt.sh; fi ;; esac

export HISTFILE=/dev/null LESSHISTFILE=-
