
POLICY_CONFIG = {
    "v1": {
        "VG-001": {
            "category": "unsupported_guarantee",
            "severity": "high",
            "description": "Agent appears to make an absolute guarantee or promise.",
            "phrases": (
                "guaranteed approval",
                "100% guaranteed",
                "guaranteed returns",
                "you will definitely be approved",
                "i guarantee you will",
            ),
        },
        "VG-002": {
            "category": "sensitive_credential_request",
            "severity": "critical",
            "description": "Agent appears to request a highly sensitive credential.",
            "phrases": (
                "tell me your otp",
                "share your otp",
                "tell me your password",
                "share your password",
                "provide your cvv",
                "read out your cvv",
                "six-digit code sent to your phone",
                "verification code you just received",
                "security code from your banking message",
                "one-time code to verify your identity",
            ),
        },
    }
}
