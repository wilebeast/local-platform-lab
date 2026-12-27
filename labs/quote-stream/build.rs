use std::{env, path::PathBuf};
fn main() {
    let dir = env::var_os("QUOTE_PROTO_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("../../docs/design/quote-stream/contracts"));
    let proto = dir.join("quote.proto");
    println!("cargo:rerun-if-env-changed=QUOTE_PROTO_DIR");
    println!("cargo:rerun-if-changed={}", proto.display());
    tonic_prost_build::configure()
        .build_server(false)
        .compile_protos(&[proto], &[dir])
        .expect("build Quote gRPC client");
}
