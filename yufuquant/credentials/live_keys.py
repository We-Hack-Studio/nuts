LIVE_KEY_REUSE_MESSAGE = "实盘凭证不能和同一用户的测试网凭证共用 API Key。"


def reuses_other_mode_key(test_net, api_key, others) -> bool:
    if not api_key:
        return False
    for other_test_net, other_api_key in others:
        if other_api_key == api_key and bool(other_test_net) != bool(test_net):
            return True
    return False


def other_mode_keys(user_id, exclude_pk=None):
    if not user_id:
        return []
    from credentials.models import Credential

    qs = Credential.objects.filter(user_id=user_id)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return [(row.test_net, row.api_key) for row in qs]


def credential_reuses_other_mode(user_id, test_net, api_key, exclude_pk=None) -> bool:
    return reuses_other_mode_key(
        test_net,
        api_key,
        other_mode_keys(user_id, exclude_pk=exclude_pk),
    )
