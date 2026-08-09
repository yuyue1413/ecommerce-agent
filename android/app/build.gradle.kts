import java.io.File
import java.net.URI
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
}

val localProperties = Properties().apply {
    val localPropertiesFile = rootProject.file("local.properties")
    if (localPropertiesFile.exists()) {
        localPropertiesFile.inputStream().use(::load)
    }
}
val apiBaseUrl: String = localProperties.getProperty("apiBaseUrl", "http://127.0.0.1:8000/")
val attachmentPublicBaseUrl: String = localProperties.getProperty("attachmentPublicBaseUrl", "")
val apiBasePort: Int = URI(apiBaseUrl).port.takeIf { it > 0 } ?: 8000

fun buildConfigString(value: String): String = "\"${value.replace("\\", "\\\\").replace("\"", "\\\"")}\""

android {
    namespace = "com.qranger.ecommerceagent"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.qranger.ecommerceagent"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"

        buildConfigField("String", "API_BASE_URL", buildConfigString(apiBaseUrl))
        buildConfigField("String", "CHAT_ATTACHMENT_PUBLIC_BASE_URL", buildConfigString(attachmentPublicBaseUrl))
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.8"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

tasks.register<Exec>("adbReverseDebug") {
    group = "android"
    description = "Optionally forward emulator port $apiBasePort to the local FastAPI backend."

    val sdkDir = localProperties.getProperty("sdk.dir")
        ?: System.getenv("ANDROID_HOME")
        ?: System.getenv("ANDROID_SDK_ROOT")

    val adbBinaryName = if (System.getProperty("os.name").lowercase().contains("windows")) {
        "adb.exe"
    } else {
        "adb"
    }

    val adbExecutable = if (sdkDir.isNullOrBlank()) {
        adbBinaryName
    } else {
        File(sdkDir, "platform-tools/$adbBinaryName").absolutePath
    }

    commandLine(adbExecutable, "reverse", "tcp:$apiBasePort", "tcp:$apiBasePort")
    isIgnoreExitValue = true
}

tasks.matching { it.name == "installDebug" }.configureEach {
    dependsOn("adbReverseDebug")
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.core.splashscreen)
    implementation(libs.coil.compose)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.kotlinx.serialization.json)

    testImplementation(libs.junit)

    debugImplementation(libs.androidx.compose.ui.tooling)
}
