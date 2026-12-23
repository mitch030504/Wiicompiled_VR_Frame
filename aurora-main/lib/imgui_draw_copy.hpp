#pragma once

#include <imgui.h>

#include <memory>

namespace aurora::imgui {
// A private copy of one frame's draw data. The frame worker encodes while the host builds the next
// ImGui frame, which rewrites the context's own lists in place (new commands start without a texture).
struct DrawDataCopy {
  ImDrawData data{};
  explicit DrawDataCopy(const ImDrawData& source) : data(source) {
    data.CmdLists.clear();
    for (int i = 0; i < source.CmdListsCount; ++i) {
      const ImDrawList* src = source.CmdLists[i];
      ImDrawList* copy = IM_NEW(ImDrawList)(src->_Data);
      copy->CmdBuffer = src->CmdBuffer;
      copy->IdxBuffer = src->IdxBuffer;
      copy->VtxBuffer = src->VtxBuffer;
      copy->Flags = src->Flags;
      data.CmdLists.push_back(copy);
    }
  }
  DrawDataCopy(const DrawDataCopy&) = delete;
  DrawDataCopy& operator=(const DrawDataCopy&) = delete;
  ~DrawDataCopy() {
    for (ImDrawList* list : data.CmdLists) {
      IM_DELETE(list);
    }
  }
};

inline std::shared_ptr<ImDrawData> copy_draw_data(const ImDrawData* source) {
  if (source == nullptr) {
    return nullptr;
  }
  auto copy = std::make_shared<DrawDataCopy>(*source);
  return {copy, &copy->data};
}
} // namespace aurora::imgui
