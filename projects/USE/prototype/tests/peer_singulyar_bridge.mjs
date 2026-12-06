import path from "node:path";
import { pathToFileURL } from "node:url";

const peerRoot = process.argv[2];
const sourceEvidenceId = process.argv[3];
const sourceText = process.argv[4] ?? "hello world";
if (!peerRoot || !sourceEvidenceId) {
  throw new Error("usage: node peer_singulyar_bridge.mjs <singulyar-checkout> <source-evidence-id>");
}
const bridgePath = path.join(
  peerRoot,
  "СВЯЗЬ",
  "SINGULYAR-LINK-0.7.0",
  "public",
  "use-translation-bridge.js",
);
const { createUSETranslationBridge } = await import(pathToFileURL(bridgePath).href);

const Translator = {
  availability: async () => "available",
  create: async () => ({
    translate: async text => text === "hello world" ? "hola mundo" : `translated:${text}`,
    destroy() {},
  }),
};
const LanguageDetector = {
  create: async () => ({
    detect: async () => [{ detectedLanguage: "en", confidence: 0.99 }],
    destroy() {},
  }),
};
const bridge = createUSETranslationBridge({ Translator, LanguageDetector });
try {
  const result = await bridge.handle({
    request_id: "peer-req-1",
    source_evidence_id: sourceEvidenceId,
    text: sourceText,
    target_language: "es",
  });
  process.stdout.write(JSON.stringify(result));
} finally {
  await bridge.destroy();
}
