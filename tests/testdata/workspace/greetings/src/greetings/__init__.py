"""A Python package to bind. It does not import its submodule words."""


class Greeter:
    """Greets with a greeting of its own."""

    def __init__(self, greeting: str) -> None:
        self.greeting = greeting

    def greet(self, name: str) -> str:
        """Greets name."""
        return f"{self.greeting}, {name}!"


class LoudGreeter(Greeter):
    """Greets in capital letters."""

    def greet(self, name: str) -> str:
        return super().greet(name).upper()


def hello(name: str) -> str:
    """Greets name with a Greeter."""
    return Greeter("Hello").greet(name)
