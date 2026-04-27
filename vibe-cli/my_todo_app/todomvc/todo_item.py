class TodoItem:
    def __init__(self, text):
        self.text = text
        self.completed = False

    def __str__(self):
        return f"{self.text} ({'Completed' if self.completed else 'Not Completed'})"