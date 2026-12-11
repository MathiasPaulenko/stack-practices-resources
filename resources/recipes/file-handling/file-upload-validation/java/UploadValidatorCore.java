import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.regex.Pattern;

public final class UploadValidatorCore {
    private UploadValidatorCore() {
    }

    private static final int MAX_FILE_BYTES = 5 * 1024 * 1024;
    static final int MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024;
    private static final int MAX_ARCHIVE_ENTRIES = 20;
    private static final Map<String, String> MIME_BY_EXTENSION = new LinkedHashMap<>();

    static {
        MIME_BY_EXTENSION.put("png", "image/png");
        MIME_BY_EXTENSION.put("jpg", "image/jpeg");
        MIME_BY_EXTENSION.put("jpeg", "image/jpeg");
        MIME_BY_EXTENSION.put("pdf", "application/pdf");
        MIME_BY_EXTENSION.put("svg", "image/svg+xml");
        MIME_BY_EXTENSION.put("zip", "application/zip");
    }

    public static class ArchiveEntry {
        String name;
        int method;
        long crc;
        long compressedSize;
        long uncompressedSize;
        long externalAttrs;
        long localOffset;
    }

    public static class ArchivePolicy {
        public int entries;
        public long uncompressedBytes;
        public String problem;
    }

    public static class ValidationResult {
        public int sizeBytes;
        public String extension;
        public boolean accepted;
        public String rejectLayer;
        public String reason;
        public Map<String, Map<String, Object>> layers = new LinkedHashMap<>();
        public ArchivePolicy archivePolicy = new ArchivePolicy();
    }

    static String extensionFor(String filename) {
        String base = filename;
        int slash = Math.max(base.lastIndexOf('/'), base.lastIndexOf('\\'));
        if (slash >= 0) base = base.substring(slash + 1);
        int dot = base.lastIndexOf('.');
        return dot == -1 ? "" : base.substring(dot + 1).toLowerCase();
    }

    static String detectBinaryMime(byte[] data) {
        if (startsWith(data, new byte[]{(byte) 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a})) return "image/png";
        if (data.length >= 3 && (data[0] & 0xff) == 0xff && (data[1] & 0xff) == 0xd8 && (data[2] & 0xff) == 0xff) return "image/jpeg";
        if (startsWith(data, "%PDF-".getBytes(StandardCharsets.ISO_8859_1))) return "application/pdf";
        if (data.length >= 4 && (u32le(data, 0) == 0x04034b50L || u32le(data, 0) == 0x06054b50L)) return "application/zip";
        return null;
    }

    static boolean startsWith(byte[] data, byte[] prefix) {
        if (data.length < prefix.length) return false;
        for (int index = 0; index < prefix.length; index++) if (data[index] != prefix[index]) return false;
        return true;
    }

    static int u16le(byte[] data, int offset) {
        return ByteBuffer.wrap(data, offset, 2).order(ByteOrder.LITTLE_ENDIAN).getShort() & 0xffff;
    }

    static long u32le(byte[] data, int offset) {
        return Integer.toUnsignedLong(ByteBuffer.wrap(data, offset, 4).order(ByteOrder.LITTLE_ENDIAN).getInt());
    }

    static List<ArchiveEntry> parseZipCentralDirectory(byte[] data) {
        int minOffset = Math.max(0, data.length - 65558);
        int eocd = -1;
        for (int index = data.length - 22; index >= minOffset; index--) {
            if (index >= 0 && u32le(data, index) == 0x06054b50L) {
                eocd = index;
                break;
            }
        }
        if (eocd == -1) throw new IllegalArgumentException("bad zip file: missing end of central directory");
        int count = u16le(data, eocd + 10);
        long offsetLong = u32le(data, eocd + 16);
        if (offsetLong > Integer.MAX_VALUE) throw new IllegalArgumentException("bad zip file: central directory too large");
        int offset = (int) offsetLong;
        List<ArchiveEntry> entries = new ArrayList<>();
        for (int index = 0; index < count; index++) {
            if (offset + 46 > data.length || u32le(data, offset) != 0x02014b50L) {
                throw new IllegalArgumentException("bad zip file: corrupt central directory");
            }
            ArchiveEntry entry = new ArchiveEntry();
            entry.method = u16le(data, offset + 10);
            entry.crc = u32le(data, offset + 16);
            entry.compressedSize = u32le(data, offset + 20);
            entry.uncompressedSize = u32le(data, offset + 24);
            int filenameLength = u16le(data, offset + 28);
            int extraLength = u16le(data, offset + 30);
            int commentLength = u16le(data, offset + 32);
            entry.externalAttrs = u32le(data, offset + 38);
            entry.localOffset = u32le(data, offset + 42);
            entry.name = new String(data, offset + 46, filenameLength, StandardCharsets.UTF_8);
            entries.add(entry);
            offset += 46 + filenameLength + extraLength + commentLength;
        }
        return entries;
    }

    static String unsafeArchiveName(String name) {
        String normalized = name.replace('\\', '/');
        if (normalized.startsWith("/") || Pattern.compile("^[A-Za-z]:/").matcher(normalized).find()) return "absolute path";
        if (Arrays.asList(normalized.split("/")).contains("..")) return "path traversal";
        return null;
    }

    public static ArchivePolicy validateArchivePreflight(List<ArchiveEntry> entries) {
        ArchivePolicy policy = new ArchivePolicy();
        if (entries.size() > MAX_ARCHIVE_ENTRIES) {
            policy.entries = entries.size();
            policy.problem = "too many entries";
            return policy;
        }

        int inspected = 0;
        for (ArchiveEntry entry : entries) {
            String unsafe = unsafeArchiveName(entry.name);
            if (unsafe != null) {
                policy.entries = inspected;
                policy.problem = "unsafe entry name: " + unsafe;
                return policy;
            }
            long mode = (entry.externalAttrs >>> 16) & 61440;
            if (mode == 40960) {
                policy.entries = inspected;
                policy.problem = "symlink entry";
                return policy;
            }
            if (entry.name.toLowerCase().endsWith(".zip")) {
                policy.entries = inspected;
                policy.problem = "nested archive";
                return policy;
            }
            policy.uncompressedBytes += entry.uncompressedSize;
            if (policy.uncompressedBytes > MAX_ARCHIVE_UNCOMPRESSED_BYTES) {
                policy.entries = inspected;
                policy.problem = "uncompressed size cap exceeded";
                return policy;
            }
            inspected++;
        }
        policy.entries = entries.size();
        return policy;
    }

    public static ArchivePolicy validateArchivePreflight(byte[] data) {
        try {
            return validateArchivePreflight(parseZipCentralDirectory(data));
        } catch (IllegalArgumentException exception) {
            ArchivePolicy policy = new ArchivePolicy();
            policy.problem = "bad zip file: " + exception.getMessage();
            return policy;
        }
    }

    static Map<String, Object> layerResult(String status, String detail) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("status", status);
        if (detail != null) result.put("detail", detail);
        return result;
    }

    static void reject(Map<String, Map<String, Object>> layers, String[] rejection, String layer, String detail) {
        rejection[0] = layer;
        rejection[1] = detail;
        layers.put(layer, layerResult("fail", detail));
    }

    public static ValidationResult validateTransport(byte[] data, String originalFilename, String declaredMime) {
        return validateTransport(data, originalFilename, declaredMime, null);
    }

    public static ValidationResult validateTransport(
            byte[] data, String originalFilename, String declaredMime, Function<String, String> filenameValidator) {
        ValidationResult result = new ValidationResult();
        String[] rejection = new String[2];

        result.sizeBytes = data.length;
        if (result.sizeBytes == 0) reject(result.layers, rejection, "size", "empty file");
        else if (result.sizeBytes > MAX_FILE_BYTES) reject(result.layers, rejection, "size", "file exceeds 5 MiB");
        else result.layers.put("size", layerResult("pass", null));

        if (rejection[0] == null && filenameValidator != null) {
            String filenameReason = filenameValidator.apply(originalFilename);
            if (filenameReason != null) reject(result.layers, rejection, "filename", filenameReason);
            else result.layers.put("filename", layerResult("pass", null));
        }

        result.extension = extensionFor(originalFilename);
        if (rejection[0] == null) {
            if (!MIME_BY_EXTENSION.containsKey(result.extension)) {
                reject(result.layers, rejection, "extension", "extension not allowed: " + (result.extension.isEmpty() ? "(none)" : result.extension));
            } else {
                result.layers.put("extension", layerResult("pass", null));
            }
        }

        if (rejection[0] == null) {
            String expectedMime = MIME_BY_EXTENSION.get(result.extension);
            if (!expectedMime.equals(declaredMime)) {
                reject(result.layers, rejection, "declared_mime", "declared " + declaredMime + ", expected " + expectedMime);
            } else {
                result.layers.put("declared_mime", layerResult("pass", null));
            }
        }

        if (rejection[0] == null) {
            String detectedMime = detectBinaryMime(data);
            String expectedMime = MIME_BY_EXTENSION.get(result.extension);
            if ("svg".equals(result.extension)) result.layers.put("magic_bytes", layerResult("pass", "text format; no binary signature"));
            else if (!expectedMime.equals(detectedMime)) {
                reject(result.layers, rejection, "magic_bytes", "detected " + (detectedMime == null ? "unknown" : detectedMime) + ", expected " + expectedMime);
            } else {
                result.layers.put("magic_bytes", layerResult("pass", null));
            }
        }

        result.rejectLayer = rejection[0];
        result.reason = rejection[1];
        result.accepted = rejection[0] == null;
        return result;
    }

    public static ValidationResult validateUploadCore(byte[] data, String originalFilename, String declaredMime) {
        ValidationResult result = validateTransport(data, originalFilename, declaredMime);
        if (result.rejectLayer == null && "zip".equals(result.extension)) {
            result.archivePolicy = validateArchivePreflight(data);
            if (result.archivePolicy.problem != null) {
                result.rejectLayer = "archive_policy";
                result.reason = result.archivePolicy.problem;
                result.layers.put("archive_policy", layerResult("fail", result.archivePolicy.problem));
            } else {
                result.layers.put("archive_policy", layerResult("pass", null));
            }
        }
        result.accepted = result.rejectLayer == null;
        return result;
    }
}
