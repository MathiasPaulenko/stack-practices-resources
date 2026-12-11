import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.zip.CRC32;
import java.util.zip.Inflater;

public class UploadValidator {
    private static final int MAX_FILE_BYTES = 5 * 1024 * 1024;
    private static final int MAX_PIXELS = 25_000_000;
    private static final int MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024;
    private static final int MAX_ARCHIVE_ENTRIES = 20;
    private static final int MAX_FILENAME_BYTES = 120;
    private static final int MAX_PNG_DECOMPRESSED_BYTES = 128 * 1024 * 1024;

    private static final Map<String, String> MIME_BY_EXTENSION = new LinkedHashMap<>();
    private static final Set<String> DANGEROUS_INTERMEDIATE_EXTENSIONS = new HashSet<>(Arrays.asList(
            "asp", "aspx", "bat", "cmd", "com", "exe", "jar", "jsp", "php", "ps1", "py", "scr", "sh"));
    private static final Set<String> WINDOWS_RESERVED_NAMES = new HashSet<>(Arrays.asList(
            "CON", "PRN", "AUX", "NUL",
            "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
            "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"));

    static {
        MIME_BY_EXTENSION.put("png", "image/png");
        MIME_BY_EXTENSION.put("jpg", "image/jpeg");
        MIME_BY_EXTENSION.put("jpeg", "image/jpeg");
        MIME_BY_EXTENSION.put("pdf", "application/pdf");
        MIME_BY_EXTENSION.put("svg", "image/svg+xml");
        MIME_BY_EXTENSION.put("zip", "application/zip");
    }

    static class ImageInfo {
        int width;
        int height;
        boolean hasExif;
    }

    static class ArchiveEntry {
        String name;
        int method;
        long crc;
        long compressedSize;
        long uncompressedSize;
        long externalAttrs;
        long localOffset;
    }

    static class ArchivePolicy {
        int entries;
        long uncompressedBytes;
        String problem;
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 5) {
            System.err.println("usage: java UploadValidator.java <file> --original-filename <name> --declared-mime <mime>");
            System.exit(2);
        }
        Path file = Path.of(args[0]);
        String originalFilename = null;
        String declaredMime = null;
        for (int index = 1; index < args.length; index += 2) {
            if ("--original-filename".equals(args[index])) originalFilename = args[index + 1];
            if ("--original-filename-hex".equals(args[index])) originalFilename = new String(hexToBytes(args[index + 1]), StandardCharsets.UTF_8);
            if ("--declared-mime".equals(args[index])) declaredMime = args[index + 1];
        }
        Map<String, Object> result = validateUpload(file, originalFilename, declaredMime);
        System.out.println(toJson(result));
    }

    static Map<String, Object> validateUpload(Path path, String originalFilename, String declaredMime) throws IOException {
        byte[] data = Files.readAllBytes(path);
        Map<String, Map<String, Object>> layers = new LinkedHashMap<>();
        String[] rejection = new String[2];

        int size = data.length;
        if (size == 0) reject(layers, rejection, "size", "empty file");
        else if (size > MAX_FILE_BYTES) reject(layers, rejection, "size", "file exceeds 5 MiB");
        else layers.put("size", layerResult("pass", null));

        if (rejection[0] == null) {
            String filenameReason = validateFilename(originalFilename);
            if (filenameReason != null) reject(layers, rejection, "filename", filenameReason);
            else layers.put("filename", layerResult("pass", null));
        }

        String ext = extensionFor(originalFilename);
        if (rejection[0] == null) {
            if (!MIME_BY_EXTENSION.containsKey(ext)) reject(layers, rejection, "extension", "extension not allowed: " + (ext.isEmpty() ? "(none)" : ext));
            else layers.put("extension", layerResult("pass", null));
        }

        if (rejection[0] == null) {
            String expectedMime = MIME_BY_EXTENSION.get(ext);
            if (!expectedMime.equals(declaredMime)) reject(layers, rejection, "declared_mime", "declared " + declaredMime + ", expected " + expectedMime);
            else layers.put("declared_mime", layerResult("pass", null));
        }

        if (rejection[0] == null) {
            String detectedMime = detectBinaryMime(data);
            String expectedMime = MIME_BY_EXTENSION.get(ext);
            if ("svg".equals(ext)) layers.put("magic_bytes", layerResult("pass", "text format; no binary signature"));
            else if (!expectedMime.equals(detectedMime)) reject(layers, rejection, "magic_bytes", "detected " + (detectedMime == null ? "unknown" : detectedMime) + ", expected " + expectedMime);
            else layers.put("magic_bytes", layerResult("pass", null));
        }

        ImageInfo imageInfo = null;
        String svgProblem = null;
        if (rejection[0] == null) {
            try {
                if ("png".equals(ext)) imageInfo = parsePng(data);
                else if ("jpg".equals(ext) || "jpeg".equals(ext)) imageInfo = parseJpeg(data);
                else if ("pdf".equals(ext)) validatePdfStructure(data);
                else if ("zip".equals(ext)) parseZipCentralDirectory(data);
                else if ("svg".equals(ext)) svgProblem = validateSvg(data);
                layers.put("structure", layerResult("pass", null));
            } catch (IllegalArgumentException exception) {
                reject(layers, rejection, "structure", exception.getMessage());
            }
        }

        Integer pixels = null;
        if (rejection[0] == null && imageInfo != null) {
            pixels = imageInfo.width * imageInfo.height;
            if (pixels > MAX_PIXELS) reject(layers, rejection, "image_dimensions", pixels + " pixels exceeds " + MAX_PIXELS);
            else layers.put("image_dimensions", layerResult("pass", null));
        }

        if (rejection[0] == null && imageInfo != null) {
            if (imageInfo.hasExif) reject(layers, rejection, "image_privacy", "EXIF metadata present; re-encode before accepting");
            else layers.put("image_privacy", layerResult("pass", null));
        }

        if (rejection[0] == null && "svg".equals(ext)) {
            if (svgProblem != null) reject(layers, rejection, "svg_content", svgProblem);
            else layers.put("svg_content", layerResult("pass", null));
        }

        ArchivePolicy archivePolicy = new ArchivePolicy();
        if (rejection[0] == null && "zip".equals(ext)) {
            archivePolicy = validateArchive(data);
            if (archivePolicy.problem != null) reject(layers, rejection, "archive_policy", archivePolicy.problem);
            else layers.put("archive_policy", layerResult("pass", null));
        }

        for (String layer : Arrays.asList("size", "filename", "extension", "declared_mime", "magic_bytes", "structure",
                "image_dimensions", "image_privacy", "svg_content", "archive_policy")) {
            layers.putIfAbsent(layer, layerResult("not_evaluated", null));
        }

        Map<String, Object> archiveJson = new LinkedHashMap<>();
        archiveJson.put("entries", archivePolicy.entries);
        archiveJson.put("uncompressed_bytes", archivePolicy.uncompressedBytes);
        archiveJson.put("bytes_written_before_rejection", 0);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("runtime", "java");
        result.put("original_filename", originalFilename);
        result.put("declared_mime", declaredMime);
        result.put("size_bytes", size);
        result.put("accepted", rejection[0] == null);
        result.put("reject_layer", rejection[0]);
        result.put("reason", rejection[1]);
        result.put("layers", layers);
        result.put("archive_policy", archiveJson);
        result.put("pixels", pixels);
        result.put("storage_key", rejection[0] == null ? "generated-server-side" : null);
        return result;
    }

    static void reject(Map<String, Map<String, Object>> layers, String[] rejection, String layer, String detail) {
        rejection[0] = layer;
        rejection[1] = detail;
        layers.put(layer, layerResult("fail", detail));
    }

    static Map<String, Object> layerResult(String status, String detail) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("status", status);
        if (detail != null) result.put("detail", detail);
        return result;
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

    static int u16be(byte[] data, int offset) {
        return ByteBuffer.wrap(data, offset, 2).order(ByteOrder.BIG_ENDIAN).getShort() & 0xffff;
    }

    static long u32be(byte[] data, int offset) {
        return Integer.toUnsignedLong(ByteBuffer.wrap(data, offset, 4).order(ByteOrder.BIG_ENDIAN).getInt());
    }

    static int u16le(byte[] data, int offset) {
        return ByteBuffer.wrap(data, offset, 2).order(ByteOrder.LITTLE_ENDIAN).getShort() & 0xffff;
    }

    static long u32le(byte[] data, int offset) {
        return Integer.toUnsignedLong(ByteBuffer.wrap(data, offset, 4).order(ByteOrder.LITTLE_ENDIAN).getInt());
    }

    static void inflateBounded(byte[] compressed, int cap) {
        Inflater inflater = new Inflater();
        inflater.setInput(compressed);
        byte[] buffer = new byte[64 * 1024];
        int total = 0;
        try {
            while (!inflater.finished()) {
                int count = inflater.inflate(buffer);
                if (count == 0 && inflater.needsInput()) break;
                total += count;
                if (total > cap) throw new IllegalArgumentException("decompressed image data cap exceeded");
            }
        } catch (java.util.zip.DataFormatException exception) {
            throw new IllegalArgumentException("invalid compressed image data");
        } finally {
            inflater.end();
        }
    }

    static ImageInfo parsePng(byte[] data) {
        byte[] signature = new byte[]{(byte) 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a};
        if (!startsWith(data, signature)) throw new IllegalArgumentException("missing PNG signature");
        int offset = 8;
        Integer width = null;
        Integer height = null;
        boolean sawIend = false;
        boolean hasExif = false;
        List<byte[]> idatParts = new ArrayList<>();
        int idatSize = 0;

        while (offset + 8 <= data.length) {
            long lengthLong = u32be(data, offset);
            if (lengthLong > Integer.MAX_VALUE) throw new IllegalArgumentException("PNG chunk too large");
            int length = (int) lengthLong;
            String type = new String(data, offset + 4, 4, StandardCharsets.ISO_8859_1);
            long endLong = (long) offset + 8 + length + 4;
            if (endLong > data.length) throw new IllegalArgumentException("truncated PNG chunk");
            int end = (int) endLong;
            byte[] payload = Arrays.copyOfRange(data, offset + 8, offset + 8 + length);
            long expectedCrc = u32be(data, offset + 8 + length);
            CRC32 crc = new CRC32();
            crc.update(type.getBytes(StandardCharsets.ISO_8859_1));
            crc.update(payload);
            if (crc.getValue() != expectedCrc) throw new IllegalArgumentException("CRC mismatch in " + type);

            if ("IHDR".equals(type)) {
                if (offset != 8 || length != 13) throw new IllegalArgumentException("IHDR must be the first 13-byte chunk");
                width = (int) u32be(payload, 0);
                height = (int) u32be(payload, 4);
            } else if ("IDAT".equals(type)) {
                idatParts.add(payload);
                idatSize += payload.length;
            } else if ("eXIf".equals(type)) {
                hasExif = true;
            } else if ("IEND".equals(type)) {
                sawIend = true;
                offset = end;
                break;
            }
            offset = end;
        }

        if (!sawIend || width == null || height == null) throw new IllegalArgumentException("missing IHDR or IEND");
        if (offset != data.length) throw new IllegalArgumentException("trailing bytes after IEND");
        if (!idatParts.isEmpty()) {
            byte[] compressed = new byte[idatSize];
            int position = 0;
            for (byte[] part : idatParts) {
                System.arraycopy(part, 0, compressed, position, part.length);
                position += part.length;
            }
            inflateBounded(compressed, MAX_PNG_DECOMPRESSED_BYTES);
        }
        ImageInfo info = new ImageInfo();
        info.width = width;
        info.height = height;
        info.hasExif = hasExif;
        return info;
    }

    static ImageInfo parseJpeg(byte[] data) {
        if (data.length < 2 || (data[0] & 0xff) != 0xff || (data[1] & 0xff) != 0xd8) throw new IllegalArgumentException("missing JPEG SOI");
        Set<Integer> frameMarkers = new HashSet<>(Arrays.asList(0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf));
        Integer width = null;
        Integer height = null;
        boolean hasExif = false;
        int offset = 2;
        boolean complete = false;

        while (offset < data.length) {
            if ((data[offset] & 0xff) != 0xff) {
                offset++;
                continue;
            }
            while (offset < data.length && (data[offset] & 0xff) == 0xff) offset++;
            if (offset >= data.length) break;
            int marker = data[offset] & 0xff;
            offset++;
            if (marker == 0xd8 || marker == 0xd9 || (marker >= 0xd0 && marker <= 0xd7)) {
                if (marker == 0xd9) {
                    complete = true;
                    break;
                }
                continue;
            }
            if (offset + 2 > data.length) throw new IllegalArgumentException("truncated JPEG marker");
            int length = u16be(data, offset);
            if (length < 2 || offset + length > data.length) throw new IllegalArgumentException("truncated JPEG segment");
            byte[] payload = Arrays.copyOfRange(data, offset + 2, offset + length);
            if (marker == 0xe1 && startsWith(payload, "Exif\0\0".getBytes(StandardCharsets.ISO_8859_1))) hasExif = true;
            if (frameMarkers.contains(marker)) {
                if (payload.length < 5) throw new IllegalArgumentException("truncated JPEG frame header");
                height = u16be(payload, 1);
                width = u16be(payload, 3);
            }
            offset += length;
            if (marker == 0xda) {
                complete = data.length >= 2 && (data[data.length - 2] & 0xff) == 0xff && (data[data.length - 1] & 0xff) == 0xd9;
                break;
            }
        }

        if (!complete) throw new IllegalArgumentException("missing JPEG EOI");
        if (width == null || height == null) throw new IllegalArgumentException("missing JPEG frame header");
        ImageInfo info = new ImageInfo();
        info.width = width;
        info.height = height;
        info.hasExif = hasExif;
        return info;
    }

    static void validatePdfStructure(byte[] data) {
        String text = new String(data, StandardCharsets.ISO_8859_1);
        if (!text.startsWith("%PDF-")) throw new IllegalArgumentException("missing PDF header");
        String tail = text.substring(Math.max(0, text.length() - 1024));
        if (!tail.contains("%%EOF")) throw new IllegalArgumentException("missing PDF EOF marker");
        if (!tail.contains("startxref")) throw new IllegalArgumentException("missing startxref");
        if (!text.contains("xref") && !text.contains("/XRef")) throw new IllegalArgumentException("missing xref table or stream");
    }

    static String validateSvg(byte[] data) {
        String text = new String(data, StandardCharsets.UTF_8);
        String loweredEntityCheck = text.toLowerCase();
        if (loweredEntityCheck.contains("<!doctype") || loweredEntityCheck.contains("<!entity")) return "doctype or entity declaration";
        if (!Pattern.compile("<svg(?:\\s|>)", Pattern.CASE_INSENSITIVE).matcher(text).find()) {
            throw new IllegalArgumentException("root element is not svg");
        }
        if (!Pattern.compile("</svg>\\s*$", Pattern.CASE_INSENSITIVE).matcher(text).find()
                && !Pattern.compile("<svg[^>]*/>\\s*$", Pattern.CASE_INSENSITIVE).matcher(text).find()) {
            throw new IllegalArgumentException("SVG is not well-formed XML");
        }
        String lowered = text.toLowerCase();
        if (lowered.contains("<script") || lowered.contains("javascript:") || lowered.contains("<foreignobject")) return "active content";
        if (Pattern.compile("\\son[a-z]+\\s*=", Pattern.CASE_INSENSITIVE).matcher(text).find()) return "event handler attribute";
        var matcher = Pattern.compile("(?:href|xlink:href)\\s*=\\s*['\"]([^'\"]+)['\"]", Pattern.CASE_INSENSITIVE).matcher(text);
        while (matcher.find()) {
            String href = matcher.group(1).toLowerCase();
            if (href.startsWith("http://") || href.startsWith("https://") || href.startsWith("//")) return "external reference";
        }
        return null;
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

    static byte[] inflateZipMember(byte[] data, ArchiveEntry entry, long remainingCap) {
        if (entry.localOffset + 30 > data.length || u32le(data, (int) entry.localOffset) != 0x04034b50L) {
            throw new IllegalArgumentException("corrupt local header");
        }
        int localOffset = (int) entry.localOffset;
        int filenameLength = u16le(data, localOffset + 26);
        int extraLength = u16le(data, localOffset + 28);
        int start = localOffset + 30 + filenameLength + extraLength;
        int end = start + (int) entry.compressedSize;
        if (end > data.length) throw new IllegalArgumentException("truncated member data");
        byte[] compressed = Arrays.copyOfRange(data, start, end);
        byte[] output;
        if (entry.method == 0) {
            output = compressed;
        } else if (entry.method == 8) {
            Inflater inflater = new Inflater(true);
            inflater.setInput(compressed);
            byte[] buffer = new byte[64 * 1024];
            java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
            try {
                while (!inflater.finished()) {
                    int count = inflater.inflate(buffer);
                    if (count == 0 && inflater.needsInput()) throw new IllegalArgumentException("truncated deflate stream");
                    out.write(buffer, 0, count);
                    if (out.size() > remainingCap || out.size() > entry.uncompressedSize) {
                        throw new IllegalArgumentException("uncompressed size cap exceeded");
                    }
                }
                output = out.toByteArray();
            } catch (java.util.zip.DataFormatException exception) {
                throw new IllegalArgumentException("corrupt deflate stream");
            } finally {
                inflater.end();
            }
        } else {
            throw new IllegalArgumentException("unsupported compression method " + entry.method);
        }
        if (output.length != entry.uncompressedSize) throw new IllegalArgumentException("uncompressed size mismatch");
        CRC32 crc = new CRC32();
        crc.update(output);
        if (crc.getValue() != entry.crc) throw new IllegalArgumentException("member CRC mismatch");
        return output;
    }

    static ArchivePolicy validateArchive(byte[] data) {
        ArchivePolicy policy = new ArchivePolicy();
        List<ArchiveEntry> entries;
        try {
            entries = parseZipCentralDirectory(data);
        } catch (IllegalArgumentException exception) {
            policy.problem = "bad zip file: " + exception.getMessage();
            return policy;
        }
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
                policy.uncompressedBytes = 0;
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
            try {
                inflateZipMember(data, entry, MAX_ARCHIVE_UNCOMPRESSED_BYTES - policy.uncompressedBytes + entry.uncompressedSize);
            } catch (IllegalArgumentException exception) {
                policy.entries = inspected;
                policy.problem = "corrupt member: " + exception.getMessage();
                return policy;
            }
            inspected++;
        }
        policy.entries = entries.size();
        return policy;
    }

    static String validateFilename(String filename) {
        if (filename == null || filename.isEmpty() || filename.equals(".") || filename.equals("..")) return "empty or dot filename";
        if (filename.contains("/") || filename.contains("\\") || filename.contains("\0")) return "path separator or NUL";
        if (!Normalizer.normalize(filename, Normalizer.Form.NFC).equals(filename)) return "filename is not Unicode NFC";
        if (filename.getBytes(StandardCharsets.UTF_8).length > MAX_FILENAME_BYTES) return "filename too long";
        if (!filename.equals(filename.trim()) || filename.endsWith(".") || filename.endsWith(" ")) return "trailing or leading normalization characters";
        for (int index = 0; index < filename.length(); index++) {
            int type = Character.getType(filename.charAt(index));
            if (type == Character.CONTROL || type == Character.FORMAT) return "control or bidirectional override character";
        }
        String stem = filename.split("\\.", 2)[0].toUpperCase();
        if (WINDOWS_RESERVED_NAMES.contains(stem)) return "reserved Windows device name";
        String[] parts = filename.toLowerCase().split("\\.");
        for (int index = 0; index < parts.length - 1; index++) {
            if (DANGEROUS_INTERMEDIATE_EXTENSIONS.contains(parts[index])) return "deceptive executable intermediate extension";
        }
        return null;
    }

    static byte[] hexToBytes(String hex) {
        byte[] out = new byte[hex.length() / 2];
        for (int index = 0; index < out.length; index++) {
            out[index] = (byte) Integer.parseInt(hex.substring(index * 2, index * 2 + 2), 16);
        }
        return out;
    }

    static String toJson(Object value) {
        if (value == null) return "null";
        if (value instanceof String string) return quote(string);
        if (value instanceof Number || value instanceof Boolean) return value.toString();
        if (value instanceof Map<?, ?> map) {
            StringBuilder out = new StringBuilder("{");
            boolean first = true;
            for (Map.Entry<?, ?> entry : map.entrySet()) {
                if (!first) out.append(',');
                first = false;
                out.append(quote(String.valueOf(entry.getKey()))).append(':').append(toJson(entry.getValue()));
            }
            return out.append('}').toString();
        }
        if (value instanceof Iterable<?> iterable) {
            StringBuilder out = new StringBuilder("[");
            boolean first = true;
            for (Object item : iterable) {
                if (!first) out.append(',');
                first = false;
                out.append(toJson(item));
            }
            return out.append(']').toString();
        }
        return quote(String.valueOf(value));
    }

    static String quote(String value) {
        StringBuilder out = new StringBuilder("\"");
        for (int index = 0; index < value.length(); index++) {
            char character = value.charAt(index);
            switch (character) {
                case '\\' -> out.append("\\\\");
                case '"' -> out.append("\\\"");
                case '\b' -> out.append("\\b");
                case '\f' -> out.append("\\f");
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                default -> {
                    if (character < 0x20) out.append(String.format("\\u%04x", (int) character));
                    else out.append(character);
                }
            }
        }
        return out.append('"').toString();
    }
}
