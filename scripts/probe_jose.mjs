import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const directory = process.argv[2]
if (!directory) throw new Error('Pass the unpacked npm package directory')
const manifest = JSON.parse(readFileSync(resolve(directory, 'package.json'), 'utf8'))
if (manifest.name !== 'jose') throw new Error('Expected the jose package')

const entry = pathToFileURL(resolve(directory, 'dist/webapi/index.js'))
const { CompactSign, compactVerify, generateKeyPair, errors } = await import(entry)
const payload = Buffer.from('catalog signing check')
const results = []
for (const alg of ['ML-DSA-44', 'ML-DSA-65', 'ML-DSA-87']) {
  const { privateKey, publicKey } = await generateKeyPair(alg)
  const jws = await new CompactSign(payload).setProtectedHeader({ alg }).sign(privateKey)
  const verified = await compactVerify(jws, publicKey, { algorithms: [alg] })
  if (verified.protectedHeader.alg !== alg || !payload.equals(verified.payload)) {
    throw new Error(`Unexpected payload or algorithm for ${alg}`)
  }

  const [header, , signature] = jws.split('.')
  const modified = [header, Buffer.from('changed').toString('base64url'), signature].join('.')
  try {
    await compactVerify(modified, publicKey, { algorithms: [alg] })
    throw new Error(`Accepted modified payload for ${alg}`)
  } catch (error) {
    if (!(error instanceof errors.JWSSignatureVerificationFailed)) throw error
  }
  results.push({ alg, verified: true, rejectedModifiedPayload: true })
}
console.log(JSON.stringify({ jose: manifest.version, node: process.versions.node,
  openssl: process.versions.openssl, results }, null, 2))
