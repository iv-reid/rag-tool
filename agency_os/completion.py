"""
Shell completion support for Agency OS CLI.

Provides bash, zsh, and fish shell completion scripts.
"""

import click

BASH_COMPLETION = """
# Agency OS CLI Bash Completion
# Add this to ~/.bashrc or ~/.bash_profile:
#   eval "$(_AGENCY_OS_COMPLETE=bash_source agency-os)"

_agency_os_completion() {
    local IFS=$'\\n'
    local response

    response=$(env COMP_WORDS="${COMP_WORDS[*]}" COMP_CWORD=$COMP_CWORD _AGENCY_OS_COMPLETE=bash_complete $1)

    for completion in $response; do
        IFS=',' read type value <<< "$completion"

        if [[ $type == 'dir' ]]; then
            COMPREPLY=()
            compopt -o dirnames
        elif [[ $type == 'file' ]]; then
            COMPREPLY=()
            compopt -o default
        elif [[ $type == 'plain' ]]; then
            COMPREPLY+=($value)
        fi
    done

    return 0
}

_agency_os_completion_setup() {
    complete -o nosort -F _agency_os_completion agency-os
}

_agency_os_completion_setup
"""

ZSH_COMPLETION = """
# Agency OS CLI Zsh Completion
# Add this to ~/.zshrc:
#   eval "$(_AGENCY_OS_COMPLETE=zsh_source agency-os)"

#compdef agency-os

_agency_os_completion() {
    local -a completions
    local -a completions_with_descriptions
    local -a response
    (( ! $+commands[agency-os] )) && return 1

    response=("${(@f)$(env COMP_WORDS="${words[*]}" COMP_CWORD=$((CURRENT-1)) _AGENCY_OS_COMPLETE=zsh_complete agency-os)}")

    for type value in ${response}; do
        if [[ $type == 'plain' ]]; then
            if [[ $value == *$'\\t'* ]]; then
                completions_with_descriptions+=("$value")
            else
                completions+=("$value")
            fi
        fi
    done

    if [ -n "$completions_with_descriptions" ]; then
        _describe -V unsorted completions_with_descriptions -U
    fi

    if [ -n "$completions" ]; then
        compadd -U -V unsorted -a completions
    fi
}

if [[ $zsh_eval_context[-1] == loadautofunc ]]; then
    _agency_os_completion "$@"
else
    compdef _agency_os_completion agency-os
fi
"""

FISH_COMPLETION = """
# Agency OS CLI Fish Completion
# Save this to ~/.config/fish/completions/agency-os.fish

function _agency_os_completion
    set -l response (env _AGENCY_OS_COMPLETE=fish_complete COMP_WORDS=(commandline -opc) COMP_CWORD=(commandline -t) agency-os)

    for completion in $response
        set -l metadata (string split "," $completion)

        if test $metadata[1] = "plain"
            echo $metadata[2]
        end
    end
end

complete -f -c agency-os -a "(_agency_os_completion)"
"""


@click.command()
@click.argument('shell', type=click.Choice(['bash', 'zsh', 'fish']))
def completion(shell: str):
    """
    Generate shell completion script.

    SHELL: Shell type (bash, zsh, or fish)

    Usage:
        # Bash
        eval "$(agency-os completion bash)"
        # or add to ~/.bashrc:
        agency-os completion bash >> ~/.bashrc

        # Zsh
        eval "$(agency-os completion zsh)"
        # or add to ~/.zshrc:
        agency-os completion zsh >> ~/.zshrc

        # Fish
        agency-os completion fish > ~/.config/fish/completions/agency-os.fish
    """
    if shell == 'bash':
        click.echo(BASH_COMPLETION)
    elif shell == 'zsh':
        click.echo(ZSH_COMPLETION)
    elif shell == 'fish':
        click.echo(FISH_COMPLETION)


if __name__ == '__main__':
    completion()
