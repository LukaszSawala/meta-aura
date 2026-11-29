// The phone UI is setup only: link the glasses, point at the hub, then lock the phone.
// Everything else is driven from the dashboard.

import MWDATCore
import SwiftUI

struct RootView: View {
  let bridge: Bridge
  @State private var hubURL = ""
  @State private var name = ""

  private var glasses: Glasses { bridge.glasses }

  var body: some View {
    NavigationStack {
      Form {
        Section("Status") {
          row("Glasses", glasses.registration == .registered ? (glasses.activeDevice == nil ? "linked, not nearby" : "ready") : "not linked")
          row("Session", glasses.sessionText)
          row("Stream", glasses.streamText)
          row("Hub", bridge.hubConnected ? "connected" : "offline")
          if let error = bridge.lastError {
            Text(error).font(.footnote).foregroundStyle(.red)
          }
        }

        Section {
          if glasses.registration == .registered {
            Button("Unlink glasses", role: .destructive) { Task { await glasses.unregister() } }
          } else {
            Button("Link glasses (opens Meta AI)") { Task { await glasses.register() } }
          }
        } footer: {
          Text("One-time link. Needs Developer Mode on the glasses in the Meta AI app.")
        }

        Section {
          TextField("Testbed name", text: $name)
          TextField("ws://<hub-ip>:8765/phone", text: $hubURL)
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .keyboardType(.URL)
          Button("Save and reconnect") { bridge.update(hubURL: hubURL, name: name) }
        } header: {
          Text("Hub")
        } footer: {
          Text("The hub prints its Phone URL on start. After that you can lock this phone.")
        }
      }
      .navigationTitle("Aura Bridge")
    }
    .onAppear {
      hubURL = bridge.hubURL
      name = bridge.name
    }
    // The mic prompt can only appear in the foreground; ask on first open.
    .task { await Microphone.requestPermission() }
  }

  private func row(_ label: String, _ value: String) -> some View {
    LabeledContent(label) { Text(value).monospaced() }
  }
}
