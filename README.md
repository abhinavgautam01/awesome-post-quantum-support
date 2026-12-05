# Awesome Post-Quantum Support

A community-maintained, source-linked catalog of **post-quantum cryptography
in open-source software**: which projects and versions implement which
algorithms, and where those implementations can actually be used.

**Last catalog review: 2026-12-05.** This is an evidence-backed starting point,
not an exhaustive survey. Rows distinguish primitive APIs from protocol
integrations and released support from prototypes.

[Algorithm guide](#algorithm-guide) |
[Libraries and runtimes](#libraries-and-runtimes) |
[Protocol integrations](#protocol-integrations) |
[Verification tools](#verification-tools) |
[Additional algorithms](#additional-algorithms) |
[Ecosystem notes](#ecosystem-notes) |
[Coverage gaps](#coverage-gaps) |
[Contribution guide](#contributing)

## Reading the tables

**First supporting release** identifies the earliest known stable release for
the feature described in that row. Different algorithms, parameter sets,
protocol uses, and defaults can have different first releases; those milestones
are labeled separately. Prereleases and yanked releases are explicitly marked.
**Unknown** means a first release has not been established, even if a later
release is known to support the feature. A first release is historical evidence,
not a recommendation to deploy that release; use supported, patched versions.

A checked date records when the source was reviewed, not local testing or
interoperability validation. **Not established** means the sources reviewed do
not establish support; it does not mean the project lacks it. **—** means an
algorithm is outside the scope of that particular row, not that it is absent.

**Language / ecosystem** identifies a relevant implementation or API language
and its package ecosystem, build system, or runtime. A system library or
source-only project is not necessarily available from a package registry.

A TLS or SSH hybrid key exchange does not by itself provide post-quantum
authentication. A cryptographic algorithm's implementation does not establish
FIPS module validation, an independent security audit, or suitability for
deployment. Check upstream guidance and compatible peer support before use.

## Algorithm guide

| Algorithm | Purpose | Standard or status | Naming caution |
| --- | --- | --- | --- |
| **ML-KEM** | Key encapsulation: establish a shared secret for use with symmetric cryptography. | [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), finalized 2024-08-13; parameter sets ML-KEM-512, ML-KEM-768, and ML-KEM-1024. | Derived from Kyber; pre-standard Kyber is not proof of final ML-KEM support. |
| **ML-DSA** | Digital signatures. | [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), finalized 2024-08-13; parameter sets ML-DSA-44, ML-DSA-65, and ML-DSA-87. | Derived from Dilithium; do not assume names or encodings are interchangeable. |
| **SLH-DSA** | Stateless hash-based digital signatures. | [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final), finalized 2024-08-13; SHA2/SHAKE families. | Based on SPHINCS+; older SPHINCS+ support alone does not establish SLH-DSA support. |
| **HQC** | Code-based key encapsulation. | [Selected by NIST](https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption) for upcoming standardization. | Selection is not a final FIPS standard. Cite the exact implemented specification. |
| **X-Wing** | Hybrid key encapsulation combining ML-KEM-768 and X25519. | [Internet-Draft](https://datatracker.ietf.org/doc/draft-connolly-cfrg-xwing-kem/). | A distinct construction from the TLS group `X25519MLKEM768`; implementations may target different draft revisions. |
| **Hybrid key exchange** | Combine a classical key exchange with a PQ KEM. | Protocol-specific, such as `X25519MLKEM768` in TLS. | Exact group names and algorithm revisions matter for interoperability. |

Refer to the NIST publications for the current standards and any errata. The
implementation tables do not imply that every parameter set is supported.

## Libraries and runtimes

This table covers algorithm implementations and APIs. Protocol capabilities
are recorded separately below.

| Project | Language / ecosystem | First supporting release | ML-KEM | ML-DSA | SLH-DSA | Scope and caveats | Primary sources | Checked |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [.NET](https://github.com/dotnet/runtime) | C#, F# / .NET SDK | **.NET 10.0.0** | `MLKem` API: 512/768/1024. | `MLDsa` API: 44/65/87. | `SlhDsa` API. | OS backend must support the algorithm, such as OpenSSL 3.5+ or Windows CNG with PQ support; check `IsSupported`. `SlhDsa` and some `MLDsa`/`MLKem` methods are experimental. | [.NET 10 cryptography notes](https://learn.microsoft.com/en-us/dotnet/core/whats-new/dotnet-10/libraries#post-quantum-cryptography-pqc), [10.0.0 reference API](https://github.com/dotnet/runtime/blob/v10.0.0/src/libraries/System.Security.Cryptography/ref/System.Security.Cryptography.cs), [platform support](https://learn.microsoft.com/en-us/dotnet/standard/security/cross-platform-cryptography) | 2026-12-05 |
| [AWS-LC](https://github.com/aws/aws-lc) | C, C++ / CMake | **1.35.0** ML-KEM; **1.40.0** ML-DSA-65; **1.41.0** ML-DSA-44/87. | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | Not established. | Early ML-DSA EVP APIs required `ENABLE_DILITHIUM`; check build settings. FIPS validation depends on the specific module and configuration; see s2n-tls for integration. | [1.35.0 release](https://github.com/aws/aws-lc/releases/tag/v1.35.0), [1.35.0 KEM identifiers](https://github.com/aws/aws-lc/blob/v1.35.0/include/openssl/nid.h), [1.40.0 EVP API](https://github.com/aws/aws-lc/blob/v1.40.0/include/openssl/evp.h), [1.41.0 release](https://github.com/aws/aws-lc/releases/tag/v1.41.0) | 2026-12-05 |
| [BoringSSL](https://github.com/google/boringssl) | C, C++ / source | **0.20240913.0** | ML-KEM-768/1024. | ML-DSA-65. | — | First dated tag containing these APIs; ML-KEM and ML-DSA-65 were added in August 2024. Upstream makes no API or ABI stability guarantee. | [Tagged ML-KEM header](https://github.com/google/boringssl/blob/0.20240913.0/include/openssl/mlkem.h), [tagged ML-DSA header](https://github.com/google/boringssl/blob/0.20240913.0/include/openssl/mldsa.h), [ML-DSA-65 introduction](https://github.com/google/boringssl/commit/0ba200173353b3f9a3527254eb16903b93170342) | 2026-12-05 |
| [BoringSSL](https://github.com/google/boringssl) | C, C++ / source | **0.20250514.0** | — | ML-DSA-87. | — | First dated tag containing this parameter set; upstream makes no API or ABI stability guarantee. | [ML-DSA-87 introduction](https://github.com/google/boringssl/commit/2a514a51baebd5a232fc64f7b082f7a8b28cd29d), [tagged header](https://github.com/google/boringssl/blob/0.20250514.0/include/openssl/mldsa.h) | 2026-12-05 |
| [BoringSSL](https://github.com/google/boringssl) | C, C++ / source | **0.20250807.0** | — | ML-DSA-44. | — | Added in July 2025 and present in this dated tag; upstream makes no API or ABI stability guarantee. | [ML-DSA-44 introduction](https://github.com/google/boringssl/commit/1a95e2a1a8a711dbf152a8e8affb98f1e0052728), [tagged header](https://github.com/google/boringssl/blob/0.20250807.0/include/openssl/mldsa.h) | 2026-12-05 |
| [Botan](https://github.com/randombit/botan) | C++ / source | **3.6.0** | Supported. | Supported. | Supported. | 3.6.1 fixed the SLH-DSA randomized-signing default. Hybrid X25519/ML-KEM-768 is enabled by default for TLS clients and servers since 3.7.0. | [3.6.0 release history](https://github.com/randombit/botan/blob/3.6.0/news.rst) | 2026-12-05 |
| [Bouncy Castle .NET](https://github.com/bcgit/bc-csharp) | C# / NuGet: `BouncyCastle.Cryptography` | **2.5.0** | Supported. | Supported. | Supported. | Upstream labels its PQ algorithms experimental. This source tree is not the FIPS version of the APIs. | [Release history](https://github.com/bcgit/bc-csharp/blob/a7823313e65df11411fea796d6a50c5ae49b60f4/crypto/ReleaseNotes.md), [NuGet 2.5.0](https://www.nuget.org/packages/BouncyCastle.Cryptography/2.5.0) | 2026-12-05 |
| [Bouncy Castle Java](https://github.com/bcgit/bc-java) | Java / Maven Central: `org.bouncycastle:bcprov-jdk18on` | **1.79** | Supported. | Supported. | Supported. | This source tree is not the separately distributed FIPS version. | [1.79 release notes](https://github.com/bcgit/bc-java/blob/r1rv79/docs/releasenotes.html) | 2026-12-05 |
| [CIRCL](https://github.com/cloudflare/circl) | Go / Go modules | **1.4.0** ML-KEM; **1.5.0** ML-DSA; **1.6.2** SLH-DSA. | Supported. | Supported. | Supported. | X-Wing was added in 1.6.0. Upstream notes that some content is experimental and some packages are not constant-time. | [1.4.0](https://github.com/cloudflare/circl/releases/tag/v1.4.0), [1.5.0](https://github.com/cloudflare/circl/releases/tag/v1.5.0), [1.6.0](https://github.com/cloudflare/circl/releases/tag/v1.6.0), [1.6.2](https://github.com/cloudflare/circl/releases/tag/v1.6.2) | 2026-12-05 |
| [`dilithium-py`](https://github.com/GiacomoPope/dilithium-py) | Python / PyPI | **1.0.0** ML-DSA. | Not established for this package. | FIPS 204 ML-DSA and predecessor Dilithium. | Not established for this package. | **Educational only:** upstream says never to use it for cryptographic applications; it is not constant-time. | [1.0.0 README](https://github.com/GiacomoPope/dilithium-py/blob/1.0.0/README.md) | 2026-12-05 |
| [Erlang/OTP](https://github.com/erlang/otp) | Erlang / OTP (BEAM) | Since **28.1** for ML-KEM/ML-DSA; **28.3** for SLH-DSA. | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | Supported. | Depends on a suitable OpenSSL backend. OTP 28.3 also adds hybrid TLS groups; 28.4 adds hybrid SSH key exchange. | [28.1 notes](https://www.erlang.org/patches/otp-28.1), [28.3 notes](https://www.erlang.org/patches/otp-28.3), [28.4 notes](https://www.erlang.org/patches/otp-28.4) | 2026-12-05 |
| [GnuTLS](https://gitlab.com/gnutls/gnutls) | C / system library | Since **3.8.8** for hybrid ML-KEM-768, **3.8.9** for ML-KEM-1024 and ML-DSA, **3.8.10** for ML-DSA TLS signatures. | Hybrid TLS groups with ML-KEM-768/1024. | FIPS 204 signatures; TLS handshake signatures since 3.8.10. | Not established. | Version 3.8.10 removes its liboqs backend and uses leancrypto for PQC. Check build dependencies and policy. | [3.8.10 release history](https://github.com/gnutls/gnutls/blob/3.8.10/NEWS) | 2026-12-05 |
| [Go standard library](https://github.com/golang/go) | Go / standard library | **Go 1.24.0** ML-KEM; **Go 1.27** ML-DSA. | `crypto/mlkem`: ML-KEM-768/1024. | `crypto/mldsa`, FIPS 204. | Not established. | Go's frozen FIPS 140-3 module v1.0 does not provide `crypto/mldsa`; module v1.26.0 or later does. See TLS milestones below. | [Go 1.24 notes](https://go.dev/doc/go1.24), [Go 1.27 notes](https://go.dev/doc/go1.27), [ML-KEM package](https://pkg.go.dev/crypto/mlkem@go1.24.0) | 2026-12-05 |
| [`kyber-py`](https://github.com/GiacomoPope/kyber-py) | Python / PyPI | **1.0** ML-KEM. | FIPS 203 ML-KEM and predecessor Kyber. | Not established for this package. | Not established for this package. | **Educational only:** upstream says never to use it for cryptographic applications; it is not constant-time. | [1.0 README](https://github.com/GiacomoPope/kyber-py/blob/v1.0/README.md) | 2026-12-05 |
| [leancrypto](https://github.com/smuellerDD/leancrypto) | C / source | **1.0.1** ML-KEM; **1.1.0** ML-DSA and SLH-DSA-SHAKE. | FIPS 203 ML-KEM. | FIPS 204 ML-DSA. | SLH-DSA-SHAKE. | 1.0.1 incorporated the final ML-KEM key-generation change; algorithms and implementations are configurable. Its Ascon-based signature variant is distinct from FIPS 205. | [1.0.1 release](https://github.com/smuellerDD/leancrypto/releases/tag/v1.0.1), [ML-KEM change](https://github.com/smuellerDD/leancrypto/commit/e9b2c17667a16c3d8b1be4b7b72f3d60897174c9), [1.1.0 release](https://github.com/smuellerDD/leancrypto/releases/tag/v1.1.0) | 2026-12-05 |
| [libcrux `libcrux-ml-dsa`](https://github.com/cryspen/libcrux) | Rust / crates.io | **0.0.3** (yanked); **0.0.4** available. | — | ML-DSA-44/65/87. | — | Separate crate; check its platform and verification scope. Do not select the yanked release for a new deployment. | [0.0.3 crate source](https://docs.rs/crate/libcrux-ml-dsa/0.0.3/source/Cargo.toml), [0.0.4 crate](https://docs.rs/crate/libcrux-ml-dsa/0.0.4), [registry API](https://crates.io/api/v1/crates/libcrux-ml-dsa) | 2026-12-05 |
| [libcrux `libcrux-ml-kem`](https://github.com/cryspen/libcrux) | Rust / crates.io | **0.0.3-alpha.1** (prerelease); **0.0.3** (yanked); **0.0.4** available. | ML-KEM-512/768/1024. | — | — | Separate crate; earlier 0.0.2 documented the FIPS 203 draft. Check platform and verification scope. | [0.0.3-alpha.1 crate](https://docs.rs/crate/libcrux-ml-kem/0.0.3-alpha.1), [registry API](https://crates.io/api/v1/crates/libcrux-ml-kem) | 2026-12-05 |
| [libgcrypt](https://github.com/gpg/libgcrypt) | C / system library | **1.12.0** final FIPS 203 changes. | Kyber implementation updated for final FIPS 203. | Final FIPS 204 compatibility not established. | Not established. | The 1.12.0 notes also announce "Dilithium (ML-DSA)"; confirm the implemented specification and API before treating it as final ML-DSA. | [1.12.4 release history](https://github.com/gpg/libgcrypt/blob/libgcrypt-1.12.4/NEWS) | 2026-12-05 |
| [liboqs](https://github.com/open-quantum-safe/liboqs) | C / CMake | **0.11.0** ML-KEM; **0.12.0** ML-DSA; **0.15.0** SLH-DSA. | Supported. | Supported. | Supported. | Research/prototyping library; `OQS_ALGS_ENABLED` controls built algorithms. Upstream does not recommend production use or protection of sensitive data. | [0.11.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.11.0), [0.12.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.12.0), [0.15.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.15.0), [0.16.0 limitations](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/README.md) | 2026-12-05 |
| [liboqs-php](https://github.com/mir-evgenii/liboqs-php) | PHP / FFI; source | **0.1.0** wrapper; first compatible backend combinations **unknown**. | ML-KEM-512/768/1024, depending on liboqs. | ML-DSA-44/65/87, depending on liboqs. | Available through liboqs. | Experimental, unaudited FFI wrapper; needs a shared liboqs with matching FFI struct layouts. The tagged README says it is not published to Packagist. | [0.1.0 README and security notes](https://github.com/mir-evgenii/liboqs-php/blob/v0.1.0/README.md), [liboqs releases](https://github.com/open-quantum-safe/liboqs/releases) | 2026-12-05 |
| [liboqs-python](https://github.com/open-quantum-safe/liboqs-python) | Python / PyPI | **Unknown** first compatible wrapper/backend combinations. | Available through liboqs. | Available through liboqs. | Available through liboqs. | Research/prototyping wrapper; enabled algorithms depend on the liboqs build. May download and build liboqs if absent. Version 0.16.0.2 fixes a key-length validation vulnerability in earlier versions. | [0.16.0.2 README](https://github.com/open-quantum-safe/liboqs-python/blob/0.16.0.2/README.md), [release and security fix](https://github.com/open-quantum-safe/liboqs-python/releases/tag/0.16.0.2), [liboqs 0.16.0 algorithms](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/README.md) | 2026-12-05 |
| [libsodium](https://github.com/jedisct1/libsodium) | C / system library | Since **1.0.22** | ML-KEM-768; X-Wing hybrid KEM. | Not established. | Not established. | The default `crypto_kem_*` API exposes X-Wing, not standalone ML-KEM. | [1.0.22 release](https://github.com/jedisct1/libsodium/releases/tag/1.0.22-RELEASE) | 2026-12-05 |
| [mldsa-native](https://github.com/pq-code-package/mldsa-native) | C / source | **1.0.0-alpha** (prerelease); **2.0.0** stable. | Not established for this project. | FIPS 204 ML-DSA. | Not established for this project. | Primitive implementation; formal-verification and timing-check claims have the documented scope and assumptions, not blanket guarantees. | [1.0.0-alpha release](https://github.com/pq-code-package/mldsa-native/releases/tag/v1.0.0-alpha), [2.0.0 release](https://github.com/pq-code-package/mldsa-native/releases/tag/v2.0.0) | 2026-12-05 |
| [mlkem-native](https://github.com/pq-code-package/mlkem-native) | C / source | **1.0.0-beta** (prerelease); **1.0.0** stable. | FIPS 203 ML-KEM. | Not established for this project. | Not established for this project. | The earlier alpha targeted the FIPS 203 draft. Formal-verification claims cover specified code and architectures. | [1.0.0-beta README](https://github.com/pq-code-package/mlkem-native/blob/v1.0.0-beta/README.md), [1.0.0 release](https://github.com/pq-code-package/mlkem-native/releases/tag/v1.0.0) | 2026-12-05 |
| [Nettle](https://git.lysator.liu.se/nettle/nettle) | C / system library | Since **4.0** for SLH-DSA. | Not established. | Not established. | Supported. | Release 4.0 introduces SLH-DSA and includes API and ABI changes. | [4.0 release history](https://github.com/gnutls/nettle/blob/nettle_4.0_release_20260205/NEWS) | 2026-12-05 |
| [`noble-post-quantum`](https://github.com/paulmillr/noble-post-quantum) | JavaScript, TypeScript / npm: `@noble/post-quantum` | **0.2.0** final FIPS 203/204/205. | Supported. | Supported. | Supported. | X-Wing arrived in 0.5.0 and Falcon Round 3 in 0.6.0; do not equate that Falcon implementation with final FN-DSA. | [0.2.0 release](https://github.com/paulmillr/noble-post-quantum/releases/tag/0.2.0), [0.5.0 release](https://github.com/paulmillr/noble-post-quantum/releases/tag/0.5.0), [0.6.0 release](https://github.com/paulmillr/noble-post-quantum/releases/tag/0.6.0) | 2026-12-05 |
| [Node.js](https://github.com/nodejs/node) | JavaScript / Node.js runtime | Since **24.7.0** for ML-KEM/ML-DSA; **24.8.0** for SLH-DSA, on the 24.x line. | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | SLH-DSA SHA2/SHAKE variants. | ML-KEM and ML-DSA are exposed in `node:crypto` and WebCrypto; SLH-DSA is supported by `node:crypto` signing APIs. Availability depends on the OpenSSL backend. | [24.7.0 release](https://nodejs.org/en/blog/release/v24.7.0), [24.8.0 release](https://nodejs.org/en/blog/release/v24.8.0), [24.8.0 API](https://github.com/nodejs/node/blob/v24.8.0/doc/api/crypto.md) | 2026-12-05 |
| [NSS](https://firefox-source-docs.mozilla.org/security/nss/) | C / system library | **3.105** ML-KEM-768; **3.118** ML-KEM-1024 and ML-DSA; **3.129** ML-KEM-512. | ML-KEM-512/768/1024. | Signing and verification interfaces. | Not established. | Hybrid `mlkem768x25519` is enabled by default in TLS; 3.129 removed pre-standard Kyber. | [3.105 notes](https://firefox-source-docs.mozilla.org/security/nss/releases/nss_3_105.html), [3.118 notes](https://firefox-source-docs.mozilla.org/security/nss/releases/nss_3_118.html), [3.129 notes](https://firefox-source-docs.mozilla.org/security/nss/releases/nss_3_129.html) | 2026-12-05 |
| [OpenJDK](https://github.com/openjdk/jdk) | Java / JDK | Since **JDK 24** | ML-KEM-512, ML-KEM-768, ML-KEM-1024 via Java security APIs. | ML-DSA-44, ML-DSA-65, ML-DSA-87 via Java security APIs. | Not established. | JEPs 496/497 deliver primitive APIs, not TLS integration. JDK 27 separately adds hybrid TLS key exchange; see below. | [JEP 496](https://openjdk.org/jeps/496), [JEP 497](https://openjdk.org/jeps/497), [JEP 527](https://openjdk.org/jeps/527) | 2026-12-05 |
| [OpenSSL](https://github.com/openssl/openssl) | C / system library | Since **3.5.0** | Supported. | Supported. | Supported. | OpenSSL 3.5 release notes say its default TLS supported-groups list includes and prefers hybrid PQC KEM groups; see protocol table. | [3.5.0 release notes](https://github.com/openssl/openssl/releases/tag/openssl-3.5.0) | 2026-12-05 |
| [oqs-provider](https://github.com/open-quantum-safe/oqs-provider) (OpenSSL) | C / OpenSSL provider | **Unknown** ML-KEM; **0.8.0** ML-DSA; **0.12.0** pure SLH-DSA. | Available through liboqs. | Available through liboqs. | Pure SLH-DSA for OpenSSL below 3.5. | Provider 0.7.0 was tested with liboqs 0.11.0, but its earliest compatible ML-KEM combination is unverified. Experimental provider; OpenSSL 3.5+ suppresses algorithms supplied by its default provider. | [0.7.0 release](https://github.com/open-quantum-safe/oqs-provider/releases/tag/0.7.0), [0.8.0 release](https://github.com/open-quantum-safe/oqs-provider/releases/tag/0.8.0), [0.12.0 release](https://github.com/open-quantum-safe/oqs-provider/releases/tag/0.12.0) | 2026-12-05 |
| [Paragonie `ext-pqcrypto`](https://github.com/paragonie/ext-pqcrypto) | PHP / extension; source | **0.1.0** | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | SHA2/SHAKE variants. | RustCrypto-backed PHP extension; also offers X-Wing. Building requires PHP 8.1+ and a nightly Rust toolchain. | [0.1.0 README](https://github.com/paragonie/ext-pqcrypto/blob/v0.1.0/README.md), [0.1.0 release](https://github.com/paragonie/ext-pqcrypto/releases/tag/v0.1.0) | 2026-12-05 |
| [Paragonie `pqcrypto_compat`](https://github.com/paragonie/pqcrypto_compat) | PHP / Packagist: `paragonie/pqcrypto_compat` | **0.1.0** | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | Not established. | PHP polyfill or optional `ext-pqcrypto`; also offers X-Wing. Upstream says it has not been independently audited. | [0.1.0 release](https://github.com/paragonie/pqcrypto_compat/releases/tag/v0.1.0), [0.3.4 README](https://github.com/paragonie/pqcrypto_compat/blob/v0.3.4/README.md), [Packagist](https://packagist.org/packages/paragonie/pqcrypto_compat) | 2026-12-05 |
| [`post_quantum_crypto`](https://github.com/Colossus-Services/post_quantum_crypto) | Dart, Flutter / pub.dev | **1.0.0** | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | SLH-DSA-SHAKE. | Pure Dart; also offers X-Wing. Upstream says no independent security review has been performed. See 2.3.1 for dependency hardening. | [1.0.0 changelog](https://pub.dev/packages/post_quantum_crypto/versions/1.0.0/changelog), [2.3.1 package](https://pub.dev/packages/post_quantum_crypto/versions/2.3.1) | 2026-12-05 |
| [`pq_crypto`](https://github.com/roman-haidarov/pq_crypto) | Ruby / RubyGems | **0.1.0** ML-KEM-768/ML-DSA-65; first gem with other sets **unknown**. | ML-KEM-512/768/1024. | ML-DSA-44/65/87. | Not established. | The changelog credits 0.4.0 for the extra sets, but that gem is not currently listed; 0.4.2 is the first listed gem with them. X-Wing draft-10 compatibility was fixed in 0.3.1; the 0.1.0 hybrid was different. Experimental and unaudited. | [Changelog](https://github.com/roman-haidarov/pq_crypto/blob/0.6.9/CHANGELOG.md), [RubyGems versions](https://rubygems.org/gems/pq_crypto/versions), [0.4.2 gem](https://rubygems.org/gems/pq_crypto/versions/0.4.2) | 2026-12-05 |
| [pyca/cryptography](https://github.com/pyca/cryptography) | Python / PyPI: `cryptography` | **47.0.0** ML-KEM/ML-DSA. | ML-KEM-768/1024. | ML-DSA-44/65/87. | Not established. | Primitive APIs require a supporting backend: 47.0.0 used AWS-LC or BoringSSL; OpenSSL 3.5+ support and packaged-wheel availability were added in 48.0.0. | [48.0.0 changelog](https://cryptography.io/en/48.0.0/changelog/), [51.0.1 ML-KEM](https://cryptography.io/en/51.0.1/hazmat/primitives/asymmetric/mlkem/), [51.0.1 ML-DSA](https://cryptography.io/en/51.0.1/hazmat/primitives/asymmetric/mldsa/) | 2026-12-05 |
| [PyCryptodome](https://github.com/Legrandin/pycryptodome) | Python / PyPI: `pycryptodome` | Since **4.1.0** for ML-DSA, **4.2.0** for ML-KEM, **4.6.0** for SLH-DSA. | ML-KEM-512/768/1024; X-Wing. | ML-DSA-44/65/87. | All twelve FIPS 205 parameter sets. | Primitive APIs; algorithm availability depends on the installed release. | [4.1.0 release](https://github.com/Legrandin/pycryptodome/releases/tag/v4.1.0), [4.2.0 release](https://github.com/Legrandin/pycryptodome/releases/tag/v4.2.0), [4.6.0 release](https://github.com/Legrandin/pycryptodome/releases/tag/v4.6.0) | 2026-12-05 |
| [Ruby/OpenSSL](https://github.com/ruby/openssl) | Ruby / RubyGems: `openssl` | **Unknown** first supporting gem. | Primitive API not established. | ML-DSA-44 signing and verification tested in 4.0.2. | Not established. | The tagged test requires OpenSSL 3.5+; TLS capabilities also depend on the linked backend and configuration. | [4.0.2 ML-DSA test](https://github.com/ruby/openssl/blob/v4.0.2/test/openssl/test_pkey.rb), [RubyGems 4.0.2](https://rubygems.org/gems/openssl/versions/4.0.2), [Ruby PQ integration discussion](https://bugs.ruby-lang.org/issues/22068) | 2026-12-05 |
| [RustCrypto `ml-dsa`](https://github.com/RustCrypto/signatures/tree/master/ml-dsa) | Rust / crates.io | **0.1.0-pre.1** (prerelease); **0.0.4** stable. | Not established for this crate. | Pure Rust implementation of FIPS 204. | Not established for this crate. | Primitive crate; the crate page says the implementation has not been independently audited. | [0.1.0-pre.1 crate](https://docs.rs/crate/ml-dsa/0.1.0-pre.1), [0.0.4 crate](https://docs.rs/crate/ml-dsa/0.0.4), [0.1.2 audit note](https://docs.rs/crate/ml-dsa/0.1.2) | 2026-12-05 |
| [RustCrypto `ml-kem`](https://github.com/RustCrypto/KEMs/tree/master/ml-kem) | Rust / crates.io | **0.2.0** final FIPS 203. | Pure Rust implementation of FIPS 203. | Not established for this crate. | Not established for this crate. | Earlier 0.1.1 targeted the FIPS draft; the crate page says the implementation has not been independently audited. | [0.2.0 crate](https://docs.rs/crate/ml-kem/0.2.0), [0.1.1 crate](https://docs.rs/crate/ml-kem/0.1.1), [0.3.4 audit note](https://docs.rs/crate/ml-kem/0.3.4) | 2026-12-05 |
| [RustCrypto `slh-dsa`](https://github.com/RustCrypto/signatures/tree/master/slh-dsa) | Rust / crates.io | **0.1.0** | Not established for this crate. | Not established for this crate. | Pure Rust implementation of FIPS 205. | Primitive crate. SLH-DSA is standardized as FIPS 205; this is not support for the legacy SPHINCS+ name/encoding. | [0.1.0 crate](https://docs.rs/crate/slh-dsa/0.1.0), [project repository](https://github.com/RustCrypto/signatures) | 2026-12-05 |
| [Swift Crypto](https://github.com/apple/swift-crypto) | Swift / Swift Package Manager | **4.0.0** | ML-KEM-768/1024; X-Wing. | ML-DSA-65/87. | Not established. | On Apple platforms, applications may use system CryptoKit; check the platform's implementation and deployment target. | [4.0.0 ML-KEM API](https://github.com/apple/swift-crypto/blob/4.0.0/Sources/Crypto/KEM/MLKEM.swift), [4.0.0 ML-DSA API](https://github.com/apple/swift-crypto/blob/4.0.0/Sources/Crypto/Signatures/MLDSA.swift), [4.0.0 release](https://github.com/apple/swift-crypto/releases/tag/4.0.0) | 2026-12-05 |
| [TF-PSA-Crypto](https://github.com/Mbed-TLS/TF-PSA-Crypto) | C / PSA; source | **1.3.0** | Not established. | Experimental pure ML-DSA-87 in the internal driver dispatch layer. | Not established. | **Not exposed to applications** in this release; the internal interface may change. | [1.3.0 release notes](https://github.com/Mbed-TLS/TF-PSA-Crypto/releases/tag/tf-psa-crypto-1.3.0) | 2026-12-05 |
| [wolfSSL](https://github.com/wolfSSL/wolfssl) | C / source, system library | **5.7.4** final ML-KEM/ML-DSA; **5.9.0** SLH-DSA. | Supported. | Supported. | Supported. | In the 5.9.4 Autoconf configuration, ML-KEM is enabled by default; ML-DSA and SLH-DSA are disabled by default. Other build systems and configurations may differ. | [5.7.4 release](https://github.com/wolfSSL/wolfssl/releases/tag/v5.7.4-stable), [5.9.0 release](https://github.com/wolfSSL/wolfssl/releases/tag/v5.9.0-stable), [5.9.4 configure options](https://github.com/wolfSSL/wolfssl/blob/v5.9.4-stable/configure.ac) | 2026-12-05 |
| [workerd](https://github.com/cloudflare/workerd) | JavaScript, TypeScript / Workers runtime | **1.20260929.1** | ML-KEM-768/1024. | ML-DSA-44/65/87. | Not established. | WebCrypto APIs require the `webcrypto_modern_algorithms` compatibility flag; the evolving API may change. | [1.20260929.1 release](https://github.com/cloudflare/workerd/releases/tag/v1.20260929.1), [tagged implementation](https://github.com/cloudflare/workerd/blob/v1.20260929.1/src/workerd/api/crypto/crypto.c%2B%2B), [Workers WebCrypto documentation](https://developers.cloudflare.com/workers/runtime-apis/web-crypto/#modern-algorithms) | 2026-12-05 |
| [Zig standard library](https://github.com/ziglang/zig) | Zig / standard library | **0.14.0** | `X25519MLKEM768` in the TLS client. | Not established. | Not established. | The evidence is for a client-side TLS integration, not general primitive or server support. | [0.14.0 TLS client](https://github.com/ziglang/zig/blob/0.14.0/lib/std/crypto/tls/Client.zig), [TLS groups](https://github.com/ziglang/zig/blob/0.14.0/lib/std/crypto/tls.zig) | 2026-12-05 |

## Protocol integrations

These rows cover specific releases and protocol behavior, not every
application built on the named library.

| Project | Language / ecosystem | First supporting release | Algorithm or group | Integration and activation | Primary sources | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| [Caddy](https://github.com/caddyserver/caddy) | Go / server | **2.10.0** for the explicit default list. | `X25519MLKEM768` | First in the server's default TLS curve preferences; earlier builds could inherit Go's defaults. Explicit configuration can override it. Key exchange, not PQ authentication. | [2.9.1 TLS defaults](https://github.com/caddyserver/caddy/blob/v2.9.1/modules/caddytls/values.go), [2.10.0 TLS defaults](https://github.com/caddyserver/caddy/blob/v2.10.0/modules/caddytls/values.go), [Go dependency](https://github.com/caddyserver/caddy/blob/v2.10.0/go.mod) | 2026-12-05 |
| [Firefox](https://github.com/mozilla/gecko-dev) | C++, Rust / browser | Since **132.0** for hybrid key exchange. | `mlkem768x25519` | TLS 1.3 hybrid key exchange. Mozilla separately reports PQ TLS authentication for private PKIs landed in November 2026, without specifying a release version. | [132 release notes](https://www.firefox.com/en-US/firefox/132.0/releasenotes/), [Mozilla transition update](https://blog.mozilla.org/en/mozilla/post-quantum-transition/) | 2026-12-05 |
| [Go `crypto/tls`](https://github.com/golang/go) | Go / standard library | Since **Go 1.24** | `X25519MLKEM768` | TLS hybrid key exchange enabled by default when `Config.CurvePreferences` is nil; `GODEBUG=tlsmlkem=0` reverts the default. This is key exchange, not PQ authentication. | [Go 1.24 release notes](https://go.dev/doc/go1.24) | 2026-12-05 |
| [Go `crypto/tls`](https://github.com/golang/go) | Go / standard library | Since **Go 1.26** | `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` | Additional hybrid TLS key exchanges enabled by default. Disable with `Config.CurvePreferences` or `GODEBUG=tlssecpmlkem=0`. | [Go 1.26 release notes](https://go.dev/doc/go1.26) | 2026-12-05 |
| [Go `crypto/tls`](https://github.com/golang/go) | Go / standard library | Since **Go 1.27** | `MLDSA44`, `MLDSA65`, `MLDSA87` | TLS 1.3 ML-DSA signature schemes for authentication; distinct from KEM key exchange. | [Go 1.27 release notes](https://go.dev/doc/go1.27) | 2026-12-05 |
| [Go `crypto/tls`](https://github.com/golang/go) | Go / standard library | Since **Go 1.27** | `MLKEM1024` | Pure ML-KEM-1024 key exchange can be explicitly enabled through `Config.CurvePreferences`; not PQ authentication. | [Go 1.27 release notes](https://go.dev/doc/go1.27) | 2026-12-05 |
| [Iroh](https://github.com/n0-computer/iroh) | Rust / crates.io | **0.98.0** for `tls-aws-lc-rs`. | `X25519MLKEM768` | Opt in using `tls-aws-lc-rs` and rustls configuration. The default feature uses `tls-ring`; classical fallback is possible and identities use Ed25519. PQ by default is planned, not established for this release. | [Handshake announcement](https://www.iroh.computer/blog/iroh-post-quantum-handshakes), [0.98.0 features](https://docs.rs/crate/iroh/0.98.0/features), [December update](https://www.iroh.computer/blog/iroh-the-nsa-and-pqc) | 2026-12-05 |
| [LibreSSL](https://github.com/libressl/portable) | C / libtls | Since **4.4.0** | `X25519MLKEM768` | Preferred TLS 1.3 group in **libtls**; this does not imply the same default in every application using LibreSSL. | [4.4.0 release notes](https://ftp.openbsd.org/pub/OpenBSD/LibreSSL/libressl-4.4.0-relnotes.txt) | 2026-12-05 |
| [NetBird](https://github.com/netbirdio/netbird) | Go / VPN application | Since **0.25.4**; deprecated in **0.82.0**. | Classic McEliece and pre-standard Kyber via Rosenpass. | Optional Rosenpass rotates WireGuard preshared keys; it remains functional but upstream discourages new deployments. Permissive mode can fall back to a classical tunnel. | [Rosenpass documentation](https://docs.netbird.io/client/post-quantum-cryptography), [0.82.0 release](https://github.com/netbirdio/netbird/releases/tag/v0.82.0) | 2026-12-05 |
| [NetBird](https://github.com/netbirdio/netbird) | Go / VPN application | Since **0.60.3** in official builds | `X25519MLKEM768` | Applies to compatible control-plane TLS connections, subject to peer and reverse-proxy support. The separate hybrid WireGuard tunnel feature is still an open PR, not released support. | [NetBird guide](https://netbird.io/knowledge-hub/post-quantum-key-exchange-ml-kem), [tunnel PR](https://github.com/netbirdio/netbird/pull/7098) | 2026-12-05 |
| [NetBird](https://github.com/netbirdio/netbird) | Go / VPN application | Since **0.78.0** in official builds | `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` | Additional Go 1.26 hybrid TLS groups for control-plane connections, subject to peer and reverse-proxy support. | [NetBird guide](https://netbird.io/knowledge-hub/post-quantum-key-exchange-ml-kem), [Go 1.26 release notes](https://go.dev/doc/go1.26) | 2026-12-05 |
| [OpenJDK](https://github.com/openjdk/jdk) | Java / JDK | Since **JDK 27** | `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` | TLS 1.3 prefers `X25519MLKEM768`; the P-256/P-384 hybrid groups are supported but not enabled by default. Key exchange is distinct from PQ authentication. | [JEP 527](https://openjdk.org/jeps/527) | 2026-12-05 |
| [OpenSSH](https://github.com/openssh/openssh-portable) | C / SSH application | **9.9**; default since **10.0**. | `mlkem768x25519-sha256` | ML-KEM-768 + X25519 hybrid SSH key exchange; distinct from user/host authentication. | [9.9 release notes](https://www.openssh.com/txt/release-9.9), [10.0 release notes](https://www.openssh.com/txt/release-10.0) | 2026-12-05 |
| [OpenSSH](https://github.com/openssh/openssh-portable) | C / SSH application | **10.4** experimental signature. | ML-DSA-44 + Ed25519 composite signature. | Initially disabled by default and used an `@openssh.com` suffix. Keys generated with this experimental version must be regenerated for 10.6. | [10.4 release notes](https://www.openssh.com/txt/release-10.4), [10.6 release notes](https://www.openssh.com/txt/release-10.6) | 2026-12-05 |
| [OpenSSH](https://github.com/openssh/openssh-portable) | C / SSH application | **10.6** signature; **10.6p2** enabled for CA signatures. | `ssh-mldsa44-ed25519` | Hybrid authentication signature enabled without the earlier vendor suffix; 10.6p2 enables it as an allowed CA signature algorithm. This is not a standalone ML-DSA SSH signature. | [10.6 release notes](https://www.openssh.com/txt/release-10.6), [10.6p2 release notes](https://www.openssh.com/txt/release-10.6p2) | 2026-12-05 |
| [OpenSSL](https://github.com/openssl/openssl) | C / TLS library | Since **3.5.0** | Hybrid PQC KEM TLS groups; default key shares include `X25519MLKEM768`. | TLS supported-groups defaults include and prefer hybrid PQC KEM groups. This does not imply PQ authentication. | [3.5.0 release notes](https://github.com/openssl/openssl/releases/tag/openssl-3.5.0) | 2026-12-05 |
| [OpenZiti](https://github.com/openziti/ziti) | Go / network applications | Since **1.6** | Go TLS hybrid ML-KEM key exchange. | Controllers and routers use it by default. Some Linux client packages use OS OpenSSL; application-to-application end-to-end encryption is separate and not yet PQ. | [OpenZiti announcement](https://blog.openziti.io/openziti-ml-kem-by-default) | 2026-12-05 |
| [rustls](https://github.com/rustls/rustls) | Rust / crates.io | **0.23.22** in `aws-lc-rs`; preferred by default since **0.23.27**. | `X25519MLKEM768` | TLS hybrid key exchange, not PQ authentication. From 0.23.48 the `aws-lc-rs` provider prefers it regardless of crate features; earlier versions could lose preference with `default-features = false`. The `ring` provider lacks PQ support. | [0.23.22 release](https://github.com/rustls/rustls/releases/tag/v%2F0.23.22), [0.23.27 release](https://github.com/rustls/rustls/releases/tag/v%2F0.23.27), [0.23.48 release](https://github.com/rustls/rustls/releases/tag/v%2F0.23.48) | 2026-12-05 |
| [s2n-tls](https://github.com/aws/s2n-tls) | C / TLS library | **1.5.6** | `X25519MLKEM768`, `SecP256r1MLKEM768` | Hybrid key exchange requires a compatible AWS-LC build and an appropriate security policy. It is not PQ authentication. | [1.5.6 release](https://github.com/aws/s2n-tls/releases/tag/v1.5.6), [group implementation](https://github.com/aws/s2n-tls/pull/4816) | 2026-12-05 |
| [s2n-tls](https://github.com/aws/s2n-tls) | C / TLS library | **1.5.19** | ML-DSA TLS authentication. | Requires AWS-LC 1.50.0+, an ML-DSA certificate, and a suitable security policy. | [1.5.19 release](https://github.com/aws/s2n-tls/releases/tag/v1.5.19), [PQ usage guide](https://github.com/aws/s2n-tls/blob/v1.7.15/docs/usage-guide/topics/ch16-post-quantum.md) | 2026-12-05 |
| [s2n-tls](https://github.com/aws/s2n-tls) | C / TLS library | **1.5.23** | `secp384r1_mlkem_1024` | Hybrid key exchange; this release adds it to the `default_pq` security policy. | [1.5.23 release](https://github.com/aws/s2n-tls/releases/tag/v1.5.23) | 2026-12-05 |
| [s2n-tls](https://github.com/aws/s2n-tls) | C / TLS library | **1.6.1** | `s2n_pure_mlkem_1024` | Pure ML-KEM-1024 key exchange, distinct from hybrid groups and PQ authentication. | [1.6.1 release](https://github.com/aws/s2n-tls/releases/tag/v1.6.1) | 2026-12-05 |
| [Tailscale](https://github.com/tailscale/tailscale) | Go / VPN application | Since stable **1.106.3** | X25519 + ephemeral ML-KEM-768. | Two 1.106+ peers automatically use hybrid WireGuard tunnel key exchange; older peers fall back to classical WireGuard. The control plane and signatures remain classical. | [1.106 changelog](https://tailscale.com/changelog#2026-12-02), [PQ key-exchange documentation](https://tailscale.com/docs/concepts/post-quantum-cryptography) | 2026-12-05 |

## Verification tools

These tools report observed configuration or interoperability; a successful
hybrid key-exchange test does not establish PQ authentication.

| Project | Language / ecosystem | First supporting release | What it checks | Scope and caveats | Primary sources | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| [Internet.nl](https://github.com/internetstandards/Internet.nl) | Python / web service | Since **1.12.0** | Three hybrid ML-KEM TLS groups for web and mail. | Informational tests; they do not affect scoring. | [1.12.0 release announcement](https://en.internet.nl/article/release-1.12/) | 2026-12-05 |

## Additional algorithms

Keep experimental, non-standardized, and predecessor algorithms separate from
final-standard support. Names and availability may change between releases.

| Project | Language / ecosystem | First supporting release | Algorithm | Documented status or change | Primary sources | Checked |
| --- | --- | --- | --- | --- | --- | --- |
| liboqs | C / CMake | **0.3.0** | Classic McEliece | Added in 0.3.0; the 0.16.0 README describes ISO consideration, not a final NIST FIPS standard. | [0.3.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.3.0), [0.16.0 algorithm table](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/README.md) | 2026-12-05 |
| liboqs | C / CMake | **0.1.0** | FrodoKEM | Present in the `master-0.1.0` tag; later releases changed variants and names. Not a final NIST FIPS standard. | [0.1.0 source](https://github.com/open-quantum-safe/liboqs/tree/master-0.1.0/src/kem/frodokem), [0.16.0 release notes](https://github.com/open-quantum-safe/liboqs/releases/tag/0.16.0) | 2026-12-05 |
| liboqs | C / CMake | **0.4.0** | HQC | Selected by NIST for upcoming standardization. The 0.16.0 release updated its implementation to the 2025-08-22 specification. | [0.4.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.4.0), [0.16.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.16.0) | 2026-12-05 |
| liboqs | C / CMake | **0.2.0** | Kyber | Pre-standard predecessor on which ML-KEM is based; not final-standard ML-KEM. | [0.2.0 release](https://github.com/open-quantum-safe/liboqs/releases/tag/0.2.0), [0.16.0 algorithm table](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/README.md) | 2026-12-05 |
| liboqs | C / CMake | **0.5.0** | `sntrup761` | Present in 0.5.0; the 0.16.0 README says it is included only for interoperability testing. | [0.5.0 algorithm table](https://github.com/open-quantum-safe/liboqs/blob/0.5.0/README.md), [0.16.0 README](https://github.com/open-quantum-safe/liboqs/blob/0.16.0/README.md) | 2026-12-05 |
| noble-post-quantum | JavaScript, TypeScript / npm | **0.6.0** | Falcon Round 3 | Pre-standard Falcon implementation; do not treat it as final FN-DSA. | [0.6.0 release](https://github.com/paulmillr/noble-post-quantum/releases/tag/0.6.0) | 2026-12-05 |
| oqs-provider | C / OpenSSL provider | **0.3.0** with liboqs 0.7.1. | HQC, FrodoKEM | The first provider release supported liboqs KEMs. Version 0.12.0 reinstated HQC and added the current salted and ephemeral FrodoKEM variants. Experimental support is not certification. | [0.3.0 release notes](https://github.com/open-quantum-safe/oqs-provider/releases/tag/0.3.0), [liboqs 0.7.1 algorithms](https://github.com/open-quantum-safe/liboqs/blob/0.7.1/README.md), [0.12.0 release](https://github.com/open-quantum-safe/oqs-provider/releases/tag/0.12.0) | 2026-12-05 |
| oqs-provider | C / OpenSSL provider | **0.12.0** | MQOM | Experimental provider support, not final-standard certification. | [0.12.0 release notes](https://github.com/open-quantum-safe/oqs-provider/releases/tag/0.12.0) | 2026-12-05 |
| Paragonie `ext-pqcrypto` | PHP / extension; source | **0.1.0** | X-Wing | Hybrid ML-KEM-768 + X25519 KEM. Check the implemented draft revision for interoperability. | [0.1.0 README](https://github.com/paragonie/ext-pqcrypto/blob/v0.1.0/README.md) | 2026-12-05 |
| Paragonie `pqcrypto_compat` | PHP / Packagist | **0.1.0** | X-Wing | Hybrid ML-KEM-768 + X25519 KEM. Check the implemented draft revision for interoperability. | [0.1.0 release](https://github.com/paragonie/pqcrypto_compat/releases/tag/v0.1.0) | 2026-12-05 |
| Ruby `pq_crypto` | Ruby / RubyGems | **0.3.1** draft-10 compatibility. | X-Wing | 0.3.0 was X-Wing-inspired but incompatible with draft-10; 0.3.1 corrected it. The 0.1.0 hybrid used a different, custom combiner. | [Changelog](https://github.com/roman-haidarov/pq_crypto/blob/0.6.9/CHANGELOG.md) | 2026-12-05 |

## Ecosystem notes

- **Rust toolchains:** The [Rust Foundation's 2026-12-04 update](https://rustfoundation.org/media/rust-post-quantum-cryptography-and-you/) reports that rustup-distributed Cargo has preferred PQ key exchange on non-Windows platforms since 1.89, but not by default on Windows. Rustup supported PQ key exchange from 1.28.0, but versions 1.28.0 through 1.29.3 did not prioritize it; 1.29.4 was planned. The article also notes platform and provider limitations, including `native-tls` on macOS. These are ecosystem guidance, not a guarantee for every connection.
- **Web PKI:** In its [2026-06-03 announcement](https://letsencrypt.org/2026/06/03/pq-certs), Let's Encrypt described plans for Merkle Tree Certificates for PQ authentication, targeting a staging environment in late 2026 and a production-ready environment in 2027. These are announced targets, not evidence that issuance has launched; authentication is separate from hybrid key exchange.
- **Cloudflare roadmap:** Its [December 2026 update](https://blog.cloudflare.com/project-quantum-leap/) targets readiness to issue Merkle Tree Certificates in Q1 2027 and full migration by the end of 2027. These are plans, not shipped open-source functionality.

## Coverage gaps

These are projects to investigate, **not claims of support or non-support**.
Contributions with versioned upstream evidence are especially welcome:

| Area | Projects awaiting a verified entry |
| --- | --- |
| Cryptographic libraries | [Tink](https://github.com/tink-crypto/tink), [Intel Cryptography Primitives Library](https://github.com/intel/ipp-crypto); libgcrypt's exact ML-DSA specification and API |
| Language and protocol integrations | Ruby standard-library consumers of OpenSSL; additional TLS, SSH, VPN, and application integrations with versioned evidence |

## Contributing

**Edit this README and open a pull request.** Small corrections, better
sources, new projects, and release updates are welcome. No generated data,
special tooling, or build step is required. If you have evidence but are unsure
how to classify it, open an issue.

### Evidence checklist

1. Link the open-source project, name the upstream component, and identify its
   language and package ecosystem or runtime. Do not use a browser or
   application version as a substitute for its cryptographic backend's version.
2. Give the first supporting release for each feature, not a later snapshot.
   Split rows or label separate milestones for different algorithms, parameter
   sets, defaults, and backend combinations. Use **Unknown** when the first
   release is unverified; mention later supporting releases only as evidence.
   Label prereleases, yanked versions, and commits explicitly.
3. Give exact algorithm names, parameter sets, and protocol groups. Keep
   final standards distinct from Kyber, Dilithium, and SPHINCS+.
4. Cite primary sources for both the version and the algorithm or integration:
   release notes, versioned docs, tagged source, or upstream tests. Prefer
   tagged/commit permalinks to moving default-branch links.
5. State scope and relevant experimental status, backend/build requirements,
   defaults, and limitations. Distinguish key exchange from authentication.
6. Add a `YYYY-MM-DD` checked date. Use **Not established** for uncertainty;
   never turn missing evidence into a claim of non-support.

Keep projects alphabetical within each table and cells concise. Escape literal
pipes as `\|`. Record removals and affected version ranges instead of assuming
support continues indefinitely. Update the overall catalog review date only
after reviewing the catalog as a whole.

### Copyable row templates

Library or runtime:

```markdown
| [Project](UPSTREAM_URL) | Language / ecosystem | X.Y.Z for stated features, or Unknown | ML-KEM coverage or Not established | ML-DSA coverage or Not established | SLH-DSA coverage or Not established | API/backend; limitations. | [Release](RELEASE_URL), [Docs](VERSIONED_DOCS_URL) | YYYY-MM-DD |
```

Protocol integration:

```markdown
| [Project](UPSTREAM_URL) | Language / ecosystem | X.Y.Z for stated feature, or Unknown | Exact algorithm/group | Scope; default or opt-in; backend; authentication caveats. | [Release](RELEASE_URL), [Docs](VERSIONED_DOCS_URL) | YYYY-MM-DD |
```

Replace every placeholder. Before submitting, preview the Markdown, check
links, and explain the evidence and any remaining uncertainty in the PR.
For an issue, include the same fields: project, language/ecosystem, version,
algorithms, scope, primary sources, limitations, and date checked.

## License

This catalog and contributions are covered by [Apache-2.0](LICENSE).
Linked projects have their own licenses.
