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
    buildTypes { debug { isMinifyEnabled = false } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    // The game zip is read in place from the APK; storing it keeps every
    // member offset addressable without extracting a copy.
    androidResources { noCompress += "zip" }
}
