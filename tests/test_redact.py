import unittest
from warriorland_ai_doctor.redact import redact_text


class RedactionTests(unittest.TestCase):
    def test_password_and_token_are_redacted(self):
        text = 'password="two words secret"\ntoken: abc123'
        result = redact_text(text)
        self.assertNotIn("two words secret", result)
        self.assertNotIn("abc123", result)
        self.assertIn("[REDACTED]", result)

    def test_bearer_is_redacted(self):
        result = redact_text("Authorization: Bearer abc.def.ghi")
        self.assertNotIn("abc.def.ghi", result)
        self.assertIn("[REDACTED]", result)

    def test_discord_webhook_is_redacted(self):
        result = redact_text("https://discord.com/api/webhooks/123456/verysecret-token")
        self.assertNotIn("verysecret-token", result)
        self.assertIn("REDACTED_DISCORD_WEBHOOK", result)

    def test_github_and_aws_tokens_are_redacted(self):
        result = redact_text("ghp_abcdefghijklmnopqrstuvwxyz1234567890 AKIA1234567890ABCDEF")
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz1234567890", result)
        self.assertNotIn("AKIA1234567890ABCDEF", result)

    def test_private_key_block_is_redacted(self):
        result = redact_text("-----BEGIN PRIVATE KEY-----\nmy-private-key-content\n-----END PRIVATE KEY-----")
        self.assertNotIn("my-private-key-content", result)
        self.assertIn("REDACTED_PRIVATE_KEY_BLOCK", result)

    def test_connection_password_is_redacted(self):
        result = redact_text("jdbc:mysql://admin:secret123@db.example/test")
        self.assertNotIn("secret123", result)
        self.assertIn("[REDACTED]", result)


if __name__ == "__main__":
    unittest.main()
