package bench;

import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.parquet.bytes.ByteBufferInputStream;
import org.apache.parquet.column.ColumnDescriptor;
import org.apache.parquet.column.page.DataPage;
import org.apache.parquet.column.page.DataPageV1;
import org.apache.parquet.column.page.DataPageV2;
import org.apache.parquet.column.page.PageReadStore;
import org.apache.parquet.column.page.PageReader;
import org.apache.parquet.hadoop.ParquetFileReader;
import org.apache.parquet.hadoop.util.HadoopInputFile;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.Blackhole;

/**
 * The page-fetch stage of Spark's vectorized Parquet reader, without Spark: for every row group
 * and column, {@code readPage()} and then {@code getBytes().toInputStream()}, which is what
 * Spark's {@code VectorizedColumnReader.readPageV1} does before decoding values.
 *
 * <p>The file is opened through Hadoop's {@code file://} filesystem, as Spark does, with the
 * default heap allocator. Data is in the OS page cache after warmup, so this measures CPU and
 * memory traffic, not the disk.
 */
@State(Scope.Benchmark)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 5, time = 2)
@Measurement(iterations = 10, time = 2)
@Fork(value = 5, jvmArgsAppend = {"-Xms4g", "-Xmx4g", "-XX:+AlwaysPreTouch"})
public class PageReadBenchmark {

  @Param({"UNCOMPRESSED", "SNAPPY", "ZSTD"})
  public String codec;

  private Configuration conf;
  private Path path;

  @Setup
  public void setup() throws Exception {
    String dir = System.getenv().getOrDefault("BENCH_DATA", "data");
    conf = new Configuration();
    path = new Path(new java.io.File(dir, codec + ".parquet").getAbsolutePath());
    if (!path.getFileSystem(conf).exists(path)) {
      throw new IllegalStateException("missing " + path + ": run bench.GenerateFiles first");
    }
    // Prove which variant this fork is measuring (override jar vs the bundled Central jar).
    Class<?> c = Class.forName("org.apache.parquet.hadoop.ColumnChunkPageReadStore");
    System.out.println("[variant] ColumnChunkPageReadStore from "
        + c.getProtectionDomain().getCodeSource().getLocation());
  }

  @Benchmark
  public long readAllPages(Blackhole bh) throws IOException {
    long bytes = 0;
    try (ParquetFileReader reader = ParquetFileReader.open(HadoopInputFile.fromPath(path, conf))) {
      List<ColumnDescriptor> columns =
          reader.getFooter().getFileMetaData().getSchema().getColumns();
      PageReadStore rowGroup;
      while ((rowGroup = reader.readNextRowGroup()) != null) {
        for (ColumnDescriptor column : columns) {
          PageReader pages = rowGroup.getPageReader(column);
          DataPage page;
          while ((page = pages.readPage()) != null) {
            ByteBufferInputStream in = page instanceof DataPageV1 v1
                ? v1.getBytes().toInputStream()
                : ((DataPageV2) page).getData().toInputStream();
            bytes += in.available();
            bh.consume(in.read()); // touch the page so nothing can stay lazy
          }
        }
      }
    }
    return bytes;
  }
}
