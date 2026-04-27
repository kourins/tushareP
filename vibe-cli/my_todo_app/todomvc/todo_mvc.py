from .todo_item import TodoItem

class TodoMVC:
    def __init__(self):
        self.items = []

    def add_item(self, text):
        self.items.append(TodoItem(text))

    def complete_item(self, index):
        if 0 <= index < len(self.items):
            self.items[index].completed = True

    def uncomplete_item(self, index):
        if 0 <= index < len(self.items):
            self.items[index].completed = False

    def delete_item(self, index):
        if 0 <= index < len(self.items):
            del self.items[index]

    def run(self):
        while True:
            print("\nToDo List:")
            for i, item in enumerate(self.items):
                print(f"{i+1}. {item}")
            action = input("Enter 'add', 'complete', 'uncomplete', or 'delete': ")
            if action == 'add':
                text = input("Enter the task: ")
                self.add_item(text)
            elif action == 'complete':
                index = int(input("Enter the task number to complete: ")) - 1
                self.complete_item(index)
            elif action == 'uncomplete':
                index = int(input("Enter the task number to uncomplete: ")) - 1
                self.uncomplete_item(index)
            elif action == 'delete':
                index = int(input("Enter the task number to delete: ")) - 1
                self.delete_item(index)
            else:
                print("Invalid command.")