// The phone screen: connect the glasses, check them, point at the hub, then lock the phone.
// Everything else is driven from the dashboard.

import MWDATCore
import SwiftUI

struct RootView: View {
  let bridge: Bridge
  @State private var hubURL = ""
  @State private var name = ""

  private var glasses: Glasses { bridge.glasses }
  private var info: GlassesInfo { bridge.glassesInfo }
  private var linked: Bool { glasses.registration == .registered }

  var body: some View {
    NavigationStack {
      Form {
        glassesSection
        activitySection
        hubSection
        setupSection
      }
      .navigationTitle("AuraBridge")
    }
    .onAppear {
      hubURL = bridge.hubURL
      name = bridge.name
    }
    // The mic prompt can only appear in the foreground; ask on first open.
    .task { await Microphone.requestPermission() }
  }

  private var glassesSection: some View {
    Section {
      row("Device", !linked ? "not linked" : info.available ? (info.name ?? "Meta glasses") : "not nearby")
      if info.available {
        row("Battery", info.battery.map { "\($0)%" } ?? "—")
        row("Worn", info.worn ?? "—")
      }
      row("Session", glasses.sessionText)
      if glasses.hasSession {
        Button("Disconnect", role: .destructive) { bridge.disconnectGlasses() }
      } else {
        Button("Connect") { bridge.connectGlasses() }.disabled(!linked)
      }
      Button("Ping glasses") { bridge.pingGlasses() }
      if let spoken = bridge.lastSpoken {
        Text("Spoke \(spoken)").font(.footnote).foregroundStyle(.secondary)
      }
    } header: {
      Text("Glasses")
    } footer: {
      Text("Connect is enough for head tracking and buttons; the camera stays off until the dashboard starts it. Ping speaks through the current audio output.")
    }
  }

  private var activitySection: some View {
    Section("Activity") {
      row("Camera", glasses.streamText)
      row("Microphone", bridge.micOn ? "on" : "off")
      row("Head tracking", bridge.motionText)
      row("Buttons", bridge.inputsText)
      if let error = bridge.lastError {
        Text(error).font(.footnote).foregroundStyle(.red)
      }
    }
  }

  private var hubSection: some View {
    Section {
      row("Status", bridge.hubConnected ? "connected" : "offline")
      TextField("Testbed name", text: $name)
      TextField("ws://<hub-ip>:8765/phone", text: $hubURL)
        .textInputAutocapitalization(.never)
        .autocorrectionDisabled()
        .keyboardType(.URL)
      Button("Save and reconnect") { bridge.update(hubURL: hubURL, name: name) }
    } header: {
      Text("Hub")
    } footer: {
      Text("The hub prints its Phone URL on start. Once connected you can lock this phone.")
    }
  }

  private var setupSection: some View {
    Section {
      if linked {
        Button("Unlink glasses", role: .destructive) { Task { await glasses.unregister() } }
      } else {
        Button("Link glasses (opens Meta AI)") { Task { await glasses.register() } }
      }
    } header: {
      Text("Setup")
    } footer: {
      Text("One-time link. Needs Developer Mode on the glasses in the Meta AI app.")
    }
  }

  private func row(_ label: String, _ value: String) -> some View {
    LabeledContent(label) { Text(value).monospaced() }
  }
}
