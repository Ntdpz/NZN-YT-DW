import java.security.MessageDigest

plugins {
    id("com.android.application")
    kotlin("android")
    id("org.jetbrains.kotlin.plugin.compose")
}
android {
    namespace = "th.ntdpz.ytdw.prototype"
    compileSdk = 34
    defaultConfig {
        applicationId = "th.ntdpz.ytdw.prototype"
        minSdk = 29
        targetSdk = 34 // Offline diagnostics only; consumer app must re-evaluate current target/FGS rules.
        versionCode = 2
        versionName = "0.2.0-queue-probe"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        ndk { abiFilters += (project.findProperty("probeAbi") as String? ?: "arm64-v8a") }
    }
    buildFeatures { compose = true }
    sourceSets.getByName("main") {
        assets.setSrcDirs(listOf("src/probe/assets"))
        jniLibs.setSrcDirs(listOf("src/probe/jniLibs"))
    }
    packaging { jniLibs.useLegacyPackaging = true }
    buildTypes { release { isMinifyEnabled = false } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
dependencies {
    implementation(files("../../build/android-audit/ffmpegkit-7.1.7/full-gpl.aar"))
    implementation("com.arthenica:smart-exception-java:0.2.1")
    implementation(project(":core"))
    implementation(platform("androidx.compose:compose-bom:2025.03.01"))
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.1")
    debugImplementation("androidx.compose.ui:ui-tooling")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation(platform("androidx.compose:compose-bom:2025.03.01"))
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
// Never distribute candidate native bundles or produce a consumer release before review gates pass.
val verifyMediaArtifact by tasks.registering {
    doLast {
        val artifact = file("../../build/android-audit/ffmpegkit-7.1.7/full-gpl.aar")
        val actual = MessageDigest.getInstance("SHA-256").digest(artifact.readBytes())
            .joinToString("") { "%02x".format(it) }
        check(actual == "07ebecf09e6adf1bec3b6ba589220b641919617a14be171be0e628f4b7aef88c") { "FFmpegKit checksum mismatch" }
    }
}
tasks.named("preBuild") { dependsOn(verifyMediaArtifact) }
tasks.configureEach {
    if (name.contains("Release")) doFirst { error("Prototype only: native/license/network/device gates are not passed") }
}
