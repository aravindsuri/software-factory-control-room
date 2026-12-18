from backend.verification import CheckResult

def test_failed_check_is_not_approval():
    result = CheckResult('API acceptance', False, 'wrong compounding')
    assert result.passed is False
