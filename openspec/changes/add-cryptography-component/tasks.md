## 1. Contract
- [ ] 1.1 Implement `BaseCipher` with abstract `encrypt` and `decrypt`
- [ ] 1.2 Add unit tests in `tests/cryptography/test_base_cipher.py`

## 2. AES-256-GCM options
- [ ] 2.1 Implement `Aes256GcmCipherOptions` (frozen, validated, key hidden from repr)
- [ ] 2.2 Add unit tests in `tests/cryptography/test_aes_256_gcm_cipher_options.py`

## 3. AES-256-GCM cipher
- [ ] 3.1 Implement `Aes256GcmCipher` (encrypt, decrypt, error mapping, logging)
- [ ] 3.2 Add unit tests in `tests/cryptography/test_aes_256_gcm_cipher.py`

## 4. Public API
- [ ] 4.1 Export `Aes256GcmCipher`, `Aes256GcmCipherOptions` and `BaseCipher` in `nexora/cryptography/__init__.py` with `__all__`
- [ ] 4.2 Export the AES-256-GCM classes in `nexora/cryptography/aes_256_gcm/__init__.py` with `__all__`

## 5. Documentation
- [ ] 5.1 Document the component in `docs/project.en.md`
- [ ] 5.2 Document the component in `docs/project.es.md`
- [ ] 5.3 Add a changelog entry
