// The headset panel's draw data must survive the host building its next frame: the frame worker is
// still encoding it then. It used to be handed over by pointer, and the worker crashed on a command
// that had no texture yet.
#include "../lib/imgui_draw_copy.hpp"

#include <cstdio>
#include <cstdlib>

#define CHECK(condition)                                                                                               \
  if (!(condition)) {                                                                                                  \
    std::fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition);                                               \
    std::exit(1);                                                                                                      \
  }

int main() {
  constexpr ImTextureID kTexture = 0x1234;
  ImGuiContext* const context = ImGui::CreateContext();
  ImGuiIO& io = ImGui::GetIO();
  io.IniFilename = nullptr;
  io.DisplaySize = {640.f, 480.f};
  io.Fonts->Build();
  io.Fonts->SetTexID(kTexture);

  ImGui::NewFrame();
  ImGui::GetForegroundDrawList()->AddText({10.f, 10.f}, IM_COL32_WHITE, "first");
  ImGui::Render();
  const auto copy = aurora::imgui::copy_draw_data(ImGui::GetDrawData());
  const int vertices = copy->TotalVtxCount;
  const ImVec2 firstVertex = copy->CmdLists[0]->VtxBuffer[0].pos;
  CHECK(copy->Valid && copy->CmdListsCount == 1 && vertices > 0);

  // The next frame is under construction: the live lists have been reset.
  ImGui::NewFrame();
  ImGui::GetForegroundDrawList()->AddRectFilled({300.f, 300.f}, {400.f, 400.f}, IM_COL32_WHITE);
  CHECK(copy->CmdLists[0]->VtxBuffer.Size == vertices);
  CHECK(copy->CmdLists[0]->VtxBuffer[0].pos.x == firstVertex.x);
  for (const ImDrawCmd& command : copy->CmdLists[0]->CmdBuffer) {
    CHECK(command.GetTexID() == kTexture);
  }
  ImGui::EndFrame();

  CHECK(aurora::imgui::copy_draw_data(nullptr) == nullptr);
  ImGui::DestroyContext(context);
  std::puts("ImGui draw data copy tests passed");
}
