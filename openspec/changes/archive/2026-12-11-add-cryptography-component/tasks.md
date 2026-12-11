## 1. Contract
- [x] 1.1 Implement `BaseCipher` with abstract `encrypt` and `decrypt`
- [x] 1.2 Add unit tests in `tests/cryptography/test_base_cipher.py`

## 2. AES-256-GCM options
- [x] 2.1 Implement `Aes256GcmCipherOptions` (frozen, validated, key hidden from repr)
- [x] 2.2 Add unit tests in `tests/cryptography/test_aes_256_gcm_cipher_options.py`

## 3. AES-256-GCM cipher
- [x] 3.1 Implement `Aes256GcmCipher` (encrypt, decrypt, error mapping, logging)
- [x] 3.2 Add unit tests in `tests/cryptography/test_aes_256_gcm_cipher.py`

## 4. Public API
- [x] 4.1 Export `Aes256GcmCipher`, `Aes256GcmCipherOptions` and `BaseCipher` in `nexora/cryptography/__init__.py` with `__all__`
- [x] 4.2 Export the AES-256-GCM classes in `nexora/cryptography/aes_256_gcm/__init__.py` with `__all__`

## 5. Documentation
- [x] 5.1 Document the component in `docs/project.en.md`
- [x] 5.2 Document the component in `docs/project.es.md`
- [x] 5.3 Add a changelog entry
