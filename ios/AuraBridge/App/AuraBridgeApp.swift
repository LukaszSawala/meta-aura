import MWDATCore
import SwiftUI

@main
struct AuraBridgeApp: App {
  @State private var bridge: Bridge

  init() {
    do {
      try Wearables.configure()
    } catch {
      NSLog("[AuraBridge] Wearables.configure failed: \(error)")
    }
    _bridge = State(initialValue: Bridge(glasses: Glasses(wearables: Wearables.shared)))
  }

  var body: some Scene {
    WindowGroup {
      RootView(bridge: bridge)
        // The Meta AI app returns here after registration and permission prompts.
        .onOpenURL { url in
          let isDAT = URLComponents(url: url, resolvingAgainstBaseURL: false)?
            .queryItems?.contains { $0.name == "metaWearablesAction" } == true
          guard isDAT else { return }
          Task { _ = try? await Wearables.shared.handleUrl(url) }
        }
    }
  }
}
