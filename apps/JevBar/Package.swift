// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "JevBar",
    platforms: [.macOS(.v14)],
    products: [
        .executable(name: "JevBar", targets: ["JevBar"]),
        .library(name: "JevBarCore", targets: ["JevBarCore"]),
    ],
    targets: [
        .target(
            name: "JevBarCore",
            linkerSettings: [.linkedFramework("Security")]
        ),
        .executableTarget(
            name: "JevBar",
            dependencies: ["JevBarCore"],
            linkerSettings: [
                .linkedFramework("AppKit"),
                .linkedFramework("Carbon"),
                .linkedFramework("ApplicationServices"),
            ]
        ),
        .testTarget(
            name: "JevBarTests",
            dependencies: ["JevBarCore"]
        ),
    ],
    swiftLanguageModes: [.v6]
)
