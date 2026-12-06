plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

val androidKeystorePath: String? = System.getenv("ANDROID_KEYSTORE_PATH")
val androidKeystorePassword: String? = System.getenv("ANDROID_KEYSTORE_PASSWORD")
val androidKeyAlias: String? = System.getenv("ANDROID_KEY_ALIAS")
val androidKeyPassword: String? = System.getenv("ANDROID_KEY_PASSWORD")
val hasReleaseSigningConfig = listOf(androidKeystorePath, androidKeystorePassword, androidKeyAlias, androidKeyPassword).all { !it.isNullOrBlank() }

val rootVersionFile = rootProject.projectDir.resolve("../VERSION")
val fallbackVersionName = if (rootVersionFile.exists()) rootVersionFile.readText().trim() else "7.0.0"
val androidVersionName: String = System.getenv("ANDROID_VERSION_NAME") ?: fallbackVersionName
@Suppress("UNCHECKED_CAST")
val releaseChannelRegistry = groovy.json.JsonSlurper()
    .parse(rootProject.projectDir.resolve("release-channels.json")) as Map<String, Any?>
@Suppress("UNCHECKED_CAST")
val releaseChannelEntries = releaseChannelRegistry["channels"] as List<Map<String, Any?>>
val releaseChannels: List<String> = releaseChannelEntries.map { it["id"] as String }
val defaultReleaseChannel: String = releaseChannelRegistry["default"] as String
val bobineChannel: String = (
    providers.gradleProperty("bobineChannel").orNull
        ?: run {
            val suffixes = releaseChannelEntries.mapNotNull { it["versionSuffix"] as String? }.joinToString("|") { Regex.escape(it) }
            val match = Regex("^v?\\d+\\.\\d+\\.\\d+[-~]($suffixes)$", RegexOption.IGNORE_CASE).find(androidVersionName.trim())
            val suffix = match?.groupValues?.get(1)?.lowercase()
            releaseChannelEntries.firstOrNull { it["versionSuffix"] == suffix && suffix != null }?.get("id") as String?
        }
        ?: defaultReleaseChannel
    ).also { channel ->
        require(channel in releaseChannels) { "bobineChannel '$channel' inconnu (attendu : $releaseChannels)" }
    }
val fallbackVersionCode: Int = try {
    val process = ProcessBuilder("git", "rev-list", "--count", "HEAD")
        .directory(rootProject.projectDir)
        .redirectErrorStream(true)
        .start()
    val output = process.inputStream.bufferedReader().readText().trim()
    process.waitFor()
    output.toIntOrNull() ?: 222
} catch (_: Exception) {
    222
}
val androidVersionCode: Int = System.getenv("ANDROID_VERSION_CODE")?.toIntOrNull() ?: fallbackVersionCode

val emulatorBuild = providers.gradleProperty("bobineEmulator").map { it.toBoolean() }.getOrElse(false)

@Suppress("UNCHECKED_CAST")
val androidToolchain = groovy.json.JsonSlurper()
    .parse(rootProject.projectDir.resolve("toolchain.json")) as Map<String, Any?>
@Suppress("UNCHECKED_CAST")
val flavorAbis = androidToolchain["abis"] as Map<String, List<String>>
val emulatorAbis: List<String> = if (emulatorBuild) flavorAbis.getValue("emulator") else emptyList()

android {
    namespace = "com.bobine.app"
    compileSdk = (androidToolchain["compile_sdk"] as Number).toInt()
    buildToolsVersion = androidToolchain["build_tools"] as String

    if (hasReleaseSigningConfig) {
        signingConfigs {
            create("release") {
                storeFile = file(androidKeystorePath!!)
                storePassword = androidKeystorePassword
                keyAlias = androidKeyAlias
                keyPassword = androidKeyPassword
            }
        }
    }

    defaultConfig {
        applicationId = "com.bobine.app"
        minSdk = (androidToolchain["min_sdk"] as Number).toInt()
        targetSdk = (androidToolchain["target_sdk"] as Number).toInt()
        versionCode = androidVersionCode
        versionName = androidVersionName
        buildConfigField("String", "BUILD_CHANNEL", "\"$bobineChannel\"")
        buildConfigField("String", "RELEASE_CHANNELS", "\"${releaseChannels.joinToString(",")}\"")
        buildConfigField("String", "DEFAULT_RELEASE_CHANNEL", "\"$defaultReleaseChannel\"")
    }

    flavorDimensions += listOf("device")
    productFlavors {
        create("mobile") {
            dimension = "device"
            ndk {
                abiFilters += flavorAbis.getValue("mobile") + emulatorAbis
            }
        }
        create("tv") {
            dimension = "device"
            applicationIdSuffix = ".tv"
            ndk {
                abiFilters += flavorAbis.getValue("tv") + emulatorAbis
            }
        }
    }

    sourceSets {
        getByName("main").res.srcDir("src/channel-$bobineChannel/res")
        getByName("tv").res.srcDir("src/tv-channel-$bobineChannel/res")
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            buildConfigField("boolean", "STORE_BUILD", "false")
            if (hasReleaseSigningConfig) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
        create("play") {
            initWith(getByName("release"))
            matchingFallbacks += listOf("release")
            buildConfigField("boolean", "STORE_BUILD", "true")
        }
        debug {
            buildConfigField("boolean", "STORE_BUILD", "false")
        }
    }

    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
    }

    buildFeatures {
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

androidComponents {
    beforeVariants(selector().all()) { variant ->
        if (emulatorBuild && variant.buildType != "debug") variant.enable = false
    }
}

val pyStageDir = layout.buildDirectory.dir("pyStage")

val buildFrontend = tasks.register<Exec>("buildFrontendStatic") {
    workingDir = rootProject.projectDir.resolve("../frontend")
    commandLine("npm", "run", "build")
    inputs.dir(workingDir.resolve("src"))
    inputs.file(workingDir.resolve("package.json"))
    inputs.file(workingDir.resolve("next.config.ts"))
    inputs.file(workingDir.resolve("tsconfig.json"))
    inputs.dir(workingDir.resolve("scripts"))
    outputs.dir(workingDir.resolve("out"))
}

val stagePythonSources = tasks.register<Copy>("stagePythonSources") {
    dependsOn(buildFrontend)
    from(rootProject.projectDir.resolve("../backend/app")) {
        into("backend/app")
        exclude("**/__pycache__/**")
    }
    from(rootProject.projectDir.resolve("../frontend/out")) {
        into("backend/frontend_out")
    }
    from(rootProject.projectDir.resolve("../VERSION")) {
        into("backend/app")
    }
    from(rootProject.projectDir.resolve("../VERSION")) {
        into("backend")
    }
    if (rootProject.projectDir.resolve("../COMMIT").exists()) {
        from(rootProject.projectDir.resolve("../COMMIT")) {
            into("backend/app")
        }
        from(rootProject.projectDir.resolve("../COMMIT")) {
            into("backend")
        }
    }
    into(pyStageDir)
}

tasks.named("preBuild") {
    dependsOn(stagePythonSources)
}
tasks.matching { it.name.startsWith("merge") && it.name.endsWith("PythonSources") }
    .configureEach { dependsOn(stagePythonSources) }

val pureWheelDir = layout.buildDirectory.dir("pureWheels")
val pureWheelSdistSha256 = rootProject.file("scripts/pure-wheels.txt").readLines()
    .filter { it.isNotBlank() }
    .associate { line -> line.split(" ").let { it[0] to it[1] } }
val pythonRequirements = file("requirements.txt").readText()
val buildPureWheels = pureWheelSdistSha256.map { (name, sha256) ->
    val version = Regex("(?m)^" + Regex.escape(name) + "==(\\S+)$").find(pythonRequirements)?.groupValues?.get(1)
        ?: error("$name is not pinned in requirements.txt")
    tasks.register<Exec>("buildPureWheel${name.replaceFirstChar { it.uppercase() }}") {
        inputs.file(rootProject.file("scripts/pure_wheel.py"))
        inputs.file(rootProject.file("scripts/pure-wheels.txt"))
        inputs.property("version", version)
        inputs.property("sha256", sha256)
        outputs.file(pureWheelDir.map { it.file("$name-$version-py3-none-any.whl") })
        commandLine("python3", rootProject.file("scripts/pure_wheel.py").path, name, version, sha256, pureWheelDir.get().asFile.path)
    }
}
tasks.matching { it.name.startsWith("install") && it.name.endsWith("PythonRequirements") }
    .configureEach { dependsOn(buildPureWheels) }

chaquopy {
    sourceSets {
        getByName("main") {
            srcDir(pyStageDir.map { it.dir("backend") })
        }
    }
    productFlavors {
        getByName("tv") { version = "3.11" }
    }
    defaultConfig {
        version = "3.13"

        pip {
            options("--find-links", pureWheelDir.get().asFile.path)
            install("-r", "requirements.txt")
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.19.1")
    implementation("androidx.appcompat:appcompat:1.8.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    "playImplementation"("com.google.android.play:app-update:2.1.0")
    testImplementation("junit:junit:4.13.2")
}
