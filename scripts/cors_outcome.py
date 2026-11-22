FAULT = {
    "1": "Client",
    "2": "Server",
    "3": "Server",
    "4": "Server configuration omission",
    "5": "Client & Server misalignment",
    "6": "Redirect target server",
    "7": "Environment / Server setup",
}

OUTCOME_OF_CODE = {
    "opaque_response_expected": "1",
    "cors_origin_missing": "2",
    "cors_origin_mismatch": "2",
    "cors_credentials_wildcard": "5",
    "cors_credentials_not_allowed": "5",
}

UNDECIDED_CODES = {"request_failed", "redirect_not_checked"}


def cors_outcome(findings):
    codes = [finding.code for finding in findings]
    for code in codes:
        if code in OUTCOME_OF_CODE:
            outcome = OUTCOME_OF_CODE[code]
            return outcome, FAULT[outcome]
    if UNDECIDED_CODES & set(codes):
        return "unknown", ""
    return "pass", ""
