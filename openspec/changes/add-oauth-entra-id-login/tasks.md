## 1. Identity provider client
- [ ] 1.1 Implement `IdentityTokens`, `LoginResult` and `UserIdentity`
- [ ] 1.2 Implement `BaseIdentityProviderClient`
- [ ] 1.3 Implement `EntraIdClient` and `EntraIdOptions`

## 2. Router
- [ ] 2.1 Implement `OAuthRouterOptions`
- [ ] 2.2 Implement `OAuthEntraIDRouter` (login, callback, logout)

## 3. Unit tests
- [ ] 3.1 Tests for `EntraIdClient` and `EntraIdOptions` with a fake Entra ID
- [ ] 3.2 Tests for `OAuthEntraIDRouter` and `OAuthRouterOptions` with a fake identity provider client

## 4. Public API
- [ ] 4.1 Export the public names in `nexora/oauth/__init__.py` with `__all__`

## 5. Documentation
- [ ] 5.1 Update `docs/project.en.md`
- [ ] 5.2 Update `docs/project.es.md`
- [ ] 5.3 Add a changelog entry
