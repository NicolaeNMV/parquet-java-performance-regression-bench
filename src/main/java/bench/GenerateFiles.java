package bench;

import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.parquet.example.data.Group;
import org.apache.parquet.example.data.simple.SimpleGroupFactory;
import org.apache.parquet.hadoop.ParquetFileWriter;
import org.apache.parquet.hadoop.ParquetWriter;
import org.apache.parquet.hadoop.example.ExampleParquetWriter;
import org.apache.parquet.hadoop.metadata.CompressionCodecName;
import org.apache.parquet.schema.MessageType;
import org.apache.parquet.schema.MessageTypeParser;

/**
 * Writes one test file per codec, with identical rows. Run once; both benchmark builds
 * (parquet 1.18.2 and main) then read the same bytes.
 *
 * <p>Dictionary encoding is off so that every value lives in data pages: the benchmark is about
 * the data-page path. Page size and row group size are parquet's defaults (1 MiB / 128 MiB)
 * unless overridden.
 */
public final class GenerateFiles {
  static final MessageType SCHEMA = MessageTypeParser.parseMessageType(
      "message row {\n"
          + "  required int64 id;\n"
          + "  required int64 amount;\n"
          + "  required double score;\n"
          + "  required binary label (UTF8);\n"
          + "}");

  public static void main(String[] args) throws Exception {
    String dir = args.length > 0 ? args[0] : "data";
    long rows = args.length > 1 ? Long.parseLong(args[1]) : 2_000_000L;
    Configuration conf = new Configuration();
    for (String codec : new String[] {"UNCOMPRESSED", "SNAPPY", "ZSTD"}) {
      Path path = new Path(dir, codec + ".parquet");
      Random rnd = new Random(42);
      SimpleGroupFactory f = new SimpleGroupFactory(SCHEMA);
      try (ParquetWriter<Group> w = ExampleParquetWriter.builder(path)
          .withConf(conf)
          .withType(SCHEMA)
          .withCompressionCodec(CompressionCodecName.valueOf(codec))
          .withDictionaryEncoding(false)
          .withWriteMode(ParquetFileWriter.Mode.OVERWRITE)
          .build()) {
        for (long i = 0; i < rows; i++) {
          w.write(f.newGroup()
              .append("id", i)
              .append("amount", (long) rnd.nextInt(1_000_000))
              .append("score", rnd.nextGaussian())
              .append("label", "customer-" + rnd.nextInt(100_000) + "-segment-" + (i % 7)));
        }
      }
      System.out.println("wrote " + path);
    }
  }
}
