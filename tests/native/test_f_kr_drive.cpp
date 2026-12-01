// Core-only fault injection: no extra public FMU input or reset interface.
#include "drive.hpp"
#include <cassert>
#include <utility>
int main(){
 for(double scale:{1.,3.14159265358979323846/180.}){
  // Every UInt16 command without Fault Reset must retain an injected Fault,
  // including Disable Voltage, Shutdown, Switch On, Enable, Halt and mode bits.
  for(unsigned word=0;word<=0xffff;++word){
   fkr::Drive faulted(scale);faulted.state=fkr::Drive::Fault;
   faulted.in.control_word=static_cast<uint16_t>(word);faulted.step(.008);
   assert(faulted.out.actual_velocity==0 && faulted.out.actual_position==0);
   if(word&0x80) {
    assert(faulted.state==fkr::Drive::Disabled);
    assert((faulted.out.status_word&0x6f)==0x40);
   } else {
    assert(faulted.state==fkr::Drive::Fault);
    assert((faulted.out.status_word&0x6f)==8);
   }
  }
  // Reset never bypasses the existing preparation/explicit Enable sequence.
  fkr::Drive ready(scale);ready.state=fkr::Drive::Fault;
  for(auto command:{std::pair<int,int>{0x80,0x40},{0,0x40},{15,0x40},
                    {6,0x21},{7,0x23},{15,0x27},{7,0x23},{6,0x21},{0,0x40}}){
   ready.in.control_word=command.first;ready.step(.008);
   assert((ready.out.status_word&0x6f)==command.second);
  }
  fkr::Drive d(scale);d.in.mode_request=6;d.initialize();
  for(int cw:{6,7,15}){d.in.control_word=cw;d.step(.008);}
  d.in.control_word=0x1f;for(int i=0;i<13;++i)d.step(.008);
  assert(d.out.status_word&0x8000);
  d.in.control_word=15;d.in.mode_request=3;d.step(.008);
  d.in.target_velocity=.1*scale;for(int i=0;i<20;++i)d.step(.008);
  d.state=fkr::Drive::Fault;d.step(.008);
  assert((d.out.status_word&0x6f)==8 && d.out.actual_velocity==0);
  double position=d.out.actual_position;
  for(int cw:{0,6,7,15,0x100,0x1f,0,0}){
   d.in.control_word=cw;d.step(.008);
   assert((d.out.status_word&0x6f)==8);
   assert(d.out.actual_position==position && d.out.actual_velocity==0);
   assert(d.out.status_word&0x8000);
  }
  d.in.control_word=0x80;d.step(.008);
  for(int cw:{6,7,15}){d.in.control_word=cw;d.step(.008);}
  assert(d.out.actual_position==position && (d.out.status_word&0x8000));
  d.in.control_word=0;d.step(.008);d.in.mode_request=6;
  for(int cw:{6,7,15}){d.in.control_word=cw;d.step(.008);}
  d.in.control_word=0x1f;d.step(.008);d.state=fkr::Drive::Fault;
  for(int i=0;i<20;++i)d.step(.008);
  assert(!(d.out.status_word&0x8000));
 }
}
