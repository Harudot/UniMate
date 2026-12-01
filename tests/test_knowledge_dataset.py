import unittest

from tests.validate_knowledge_dataset import validate
from unimate.knowledge import chunk_text


class KnowledgeDatasetTests(unittest.TestCase):
    def test_supplied_dataset_metadata_references_and_duplicates(self):
        result = validate()
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["manifest_documents"], 23)

    def test_large_fenced_code_block_remains_whole(self):
        code = "```java\n" + "switch (value) { case 1 -> run(); }\n" * 40 + "```"
        chunks = list(chunk_text("## Example\n\nExplanation.\n\n" + code, 200))
        self.assertTrue(any(code in chunk for chunk in chunks))
        self.assertTrue(all(chunk.count("```") % 2 == 0 for chunk in chunks))


if __name__ == "__main__":
    unittest.main()
