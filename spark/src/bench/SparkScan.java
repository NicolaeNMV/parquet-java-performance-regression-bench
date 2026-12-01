package bench;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.List;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

/**
 * End-to-end check: a single-threaded Spark scan that decodes every column of the same files the
 * JMH benchmark reads. One JVM = one sample; the variant (parquet override jar) is chosen by the
 * caller's classpath.
 *
 * <p>Query: sum of each numeric column plus sum(length(label)), so the vectorized reader must
 * decode all four columns. Aggregate pushdown is off by default and does not apply to sum.
 *
 * <p>Writes a JMH-shaped JSON file so scripts/compare.py can analyse it.
 * Args: dataDir codec warmupRuns measuredRuns outJson
 */
public final class SparkScan {
  public static void main(String[] args) throws Exception {
    String dir = args[0], codec = args[1], out = args[4];
    int warmup = Integer.parseInt(args[2]), runs = Integer.parseInt(args[3]);

    Class<?> c = Class.forName("org.apache.parquet.hadoop.ColumnChunkPageReadStore");
    System.out.println("[variant] ColumnChunkPageReadStore from "
        + c.getProtectionDomain().getCodeSource().getLocation());
    System.out.println("[parquet] " + Class.forName("org.apache.parquet.hadoop.ParquetFileReader")
        .getProtectionDomain().getCodeSource().getLocation());

    SparkSession spark = SparkSession.builder()
        .master("local[1]")
        .appName("parquet-copy-e2e")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "localhost")
        .config("spark.sql.files.maxPartitionBytes", "1g") // one task reads the whole file
        .config("spark.sql.shuffle.partitions", "1")
        .getOrCreate();
    spark.sparkContext().setLogLevel("ERROR");
    String path = new java.io.File(dir, codec + ".parquet").getAbsolutePath();

    // Bytes allocated by all live threads during each query (the local[1] executor thread is
    // pooled and outlives a query). Deterministic, unlike wall-clock time.
    com.sun.management.ThreadMXBean tmx = (com.sun.management.ThreadMXBean)
        java.lang.management.ManagementFactory.getThreadMXBean();
    Row check = null;
    List<Double> ms = new ArrayList<>();
    List<Long> alloc = new ArrayList<>();
    for (int i = 0; i < warmup + runs; i++) {
      long a0 = allocated(tmx);
      long t0 = System.nanoTime();
      Row r = spark.read().parquet(path)
          .selectExpr("sum(id)", "sum(amount)", "sum(score)", "sum(length(label))")
          .collectAsList().get(0);
      long t1 = System.nanoTime();
      long a1 = allocated(tmx);
      if (check == null) {
        check = r;
      } else if (!check.equals(r)) {
        throw new IllegalStateException("result changed: " + check + " vs " + r);
      }
      if (i >= warmup) {
        ms.add((t1 - t0) / 1e6);
        alloc.add(a1 - a0);
      }
    }
    System.out.println("[result] " + check);
    System.out.println("[ms] " + ms);
    System.out.println("[alloc bytes/query] " + alloc);
    long medAlloc = alloc.stream().sorted().toList().get(alloc.size() / 2);

    StringBuilder raw = new StringBuilder();
    for (double v : ms) {
      raw.append(raw.length() == 0 ? "" : ",").append(v);
    }
    try (PrintWriter w = new PrintWriter(new FileWriter(out))) {
      w.println("[{\"benchmark\":\"SparkScan\",\"params\":{\"codec\":\"" + codec + "\"},"
          + "\"primaryMetric\":{\"rawData\":[[" + raw + "]]},"
          + "\"secondaryMetrics\":{\"gc.alloc.rate.norm\":{\"score\":" + medAlloc + "}}}]");
    }
    spark.stop();
  }

  private static long allocated(com.sun.management.ThreadMXBean tmx) {
    long sum = 0;
    for (long b : tmx.getThreadAllocatedBytes(tmx.getAllThreadIds())) {
      if (b > 0) {
        sum += b;
      }
    }
    return sum;
  }
}
