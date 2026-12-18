#!/usr/bin/env python
"""
url: https://github.com/prompt-toolkit/python-prompt-toolkit/tree/master/examples/prompts/auto-completion
Demonstration of a custom completer class and the possibility of styling
completions independently by passing formatted text objects to the "display"
and "display_meta" arguments of "Completion".
"""
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.shortcuts import CompleteStyle, prompt




class mainTaskCompleter(Completer):
    tasks = [
        "next",
        "skip",
        "quit",
        "add",
        "discuss",
    ]

    task_meta = {
        "next": HTML("Go Next."),
        "skip": HTML("Skip this test."),
        "quit": HTML("End the current session."),
        "add": HTML("Add custom waf."),
        "discuss": HTML("Can only be used at the bypass method choose.")
    }

    task_details = """
Below are the available tasks:
 - next: Go Next.
 - skip: Skip this test.
 - quit: End the current session."""

    def get_completions(self, document, complete_event):
        word = document.get_word_before_cursor()
        for task in self.tasks:
            if task.startswith(word):
                yield Completion(
                    task,
                    start_position=-len(word),
                    display=task,
                    display_meta=self.task_meta.get(task),
                )


def main_task_entry(text="> "):
    """
    Entry point for the task prompt. Auto-complete
    """
    task_completer = mainTaskCompleter()
    while True:
        result = prompt(text, completer=task_completer)
        if result not in task_completer.tasks:
            print("Invalid task, try again.")
        else:
            return result




if __name__ == "__main__":
    main_task_entry()
