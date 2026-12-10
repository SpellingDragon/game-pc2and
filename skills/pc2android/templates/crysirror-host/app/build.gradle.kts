plugins { id("com.android.application") }
android {
    namespace = "org.crysirror.player"
    compileSdk = 36
    defaultConfig {
        applicationId = "__APPLICATION_ID__"
        minSdk = 28
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        ndk { abiFilters += listOf("__ABI__") }
    }
    // game.pak is a zstd stream; AGP must not deflate it a second time.
    androidResources { noCompress.addAll(listOf("pak")) }
    buildTypes { debug { isMinifyEnabled = false } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    // The game zip is read in place from the APK; storing it keeps every
    // member offset addressable without extracting a copy.
    androidResources { noCompress += "zip" }
}
dependencies {
    // Maven Central com/github/luben/zstd-jni/1.5.6-8/zstd-jni-1.5.6-8.pom, HTTP 200 on 2026-12-06.
    implementation("com.github.luben:zstd-jni:1.5.6-8@aar")
}
