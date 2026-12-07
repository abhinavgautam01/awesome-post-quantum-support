import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import javax.net.ssl.SSLContext;

public class ProviderSigning {
    static final String ML = "ML-DSA-65";

    static void row(String... fields) {
        for (String field : fields) {
            if (field.contains("\t") || field.contains("\n")) throw new IllegalArgumentException(field);
        }
        System.out.println(String.join("\t", fields));
    }

    static void check(String selection, Provider provider, String keyAlg, String signAlg) {
        String stage = "key_pair_generator_lookup";
        try {
            KeyPairGenerator gen = provider == null ? KeyPairGenerator.getInstance(keyAlg)
                    : KeyPairGenerator.getInstance(keyAlg, provider);
            stage = "generate";
            if (keyAlg.equals("RSA")) gen.initialize(2048);
            KeyPair pair = gen.generateKeyPair();
            stage = "signature_lookup";
            Signature sig = provider == null ? Signature.getInstance(signAlg) : Signature.getInstance(signAlg, provider);
            stage = "sign_and_verify";
            byte[] message = "public API inventory".getBytes(StandardCharsets.UTF_8);
            sig.initSign(pair.getPrivate());
            sig.update(message);
            byte[] signed = sig.sign();
            sig.initVerify(pair.getPublic());
            sig.update(message);
            boolean good = sig.verify(signed);
            message[0] ^= 1;
            sig.update(message);
            boolean changed = sig.verify(signed);
            if (!good || changed) throw new GeneralSecurityException("message control");
            row("call", selection, signAlg, "verified", gen.getProvider().getName(), sig.getProvider().getName());
        } catch (NoSuchAlgorithmException ex) {
            row("call", selection, signAlg, "unavailable", stage, ex.getClass().getSimpleName());
        } catch (GeneralSecurityException | RuntimeException | LinkageError ex) {
            row("call", selection, signAlg, "error", stage, ex.getClass().getName());
        }
    }

    public static void main(String[] args) throws Exception {
        for (String key : new String[]{"java.vendor","java.runtime.version","java.vm.name","java.version","os.name","os.arch"})
            row("property", key, System.getProperty(key));
        for (Provider p : Security.getProviders()) row("registered", p.getName());
        row("ssl_context", SSLContext.getDefault().getProvider().getName());
        check("default", null, "RSA", "SHA256withRSA");
        check("default", null, ML, ML);
        try {
            row("signature_lookup", Signature.getInstance(ML).getProvider().getName());
        } catch (NoSuchAlgorithmException ex) {
            row("signature_lookup", "unavailable");
        }
        for (Provider p : Security.getProviders()) {
            if (p.getService("KeyPairGenerator", ML) != null || p.getService("Signature", ML) != null)
                check(p.getName(), p, ML, ML);
        }
    }
}
