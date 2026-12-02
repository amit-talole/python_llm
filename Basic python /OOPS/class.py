class STUDENT:
    def __init__(self, name, age):
        self.name = name
        self.age = age

    def display(self):
        print(f"Name: {self.name}, Age: {self.age}")

s1 = STUDENT("Amit", 25)
s1.display()  # Output: Name: Amit, Age: 25


s1 = STUDENT("Talole", 25)
s1.display() 