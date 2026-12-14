import json
from collections import Counter

with open("evaluation/expanded_evaluation_dataset.json", "r") as file:
    data = json.load(file)

for item in data:
    print(
        item["question_id"],
        "| Answerability:", item.get("answerability"),
        "| Category:", item.get("category")
    )

print("\nAnswerability counts:")
print(Counter(item.get("answerability") for item in data))